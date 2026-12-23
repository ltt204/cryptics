"""Daily job: scrape the help center, upload only new/changed articles to an OpenAI vector store."""
import hashlib
import logging
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openai import OpenAI

from .services.scraper_service import fetch_articles, get_slug_from_url, to_markdown

STORE_NAME = os.getenv("VECTOR_STORE_NAME", "kb-support-articles")
OUT_DIR = Path(os.getenv("OUT_DIR", "out"))
# Static chunking: 800-token chunks, 200 overlap. Articles are short and heading-structured,
# so a chunk is roughly one section and the overlap keeps steps from being cut in half.
MAX_TOKENS, OVERLAP = 800, 200
CHUNKING = {"type": "static", "static": {"max_chunk_size_tokens": MAX_TOKENS, "chunk_overlap_tokens": OVERLAP}}

log = logging.getLogger("job")


def plan(docs, existing):
    """Compare scraped docs {article_id: hash} with store files [{file_id, article_id, hash, ok}].

    Returns added/updated/skipped article ids, plus file ids to delete: `replaced`
    (old version of an updated article, or a file that failed to index) and
    `removed` (article no longer published). The store itself is the state.
    """
    by_id = {e["article_id"]: e for e in existing if e["ok"]}
    added = [i for i in docs if i not in by_id]
    updated = [i for i in docs if i in by_id and by_id[i]["hash"] != docs[i]]
    skipped = [i for i in docs if i in by_id and by_id[i]["hash"] == docs[i]]
    removed = [e["file_id"] for e in by_id.values() if e["article_id"] not in docs]
    replaced = [by_id[i]["file_id"] for i in updated] + [e["file_id"] for e in existing if not e["ok"]]
    return {"added": added, "updated": updated, "skipped": skipped, "removed": removed, "replaced": replaced}


def est_chunks(md):
    # The API does not report chunk counts, so estimate from ~4 chars/token.
    tokens = len(md) / 4
    return max(1, math.ceil((tokens - OVERLAP) / (MAX_TOKENS - OVERLAP)))


def get_store(client):
    for vs in client.vector_stores.list(limit=100):
        if vs.name == STORE_NAME:
            return vs
    return client.vector_stores.create(name=STORE_NAME)


def list_existing(client, vs_id):
    return [
        {
            "file_id": f.id,
            "article_id": (f.attributes or {}).get("article_id"),
            "hash": (f.attributes or {}).get("hash"),
            "ok": f.status == "completed",
        }
        for f in client.vector_stores.files.list(vs_id, limit=100)
    ]


def upload(client, vs_id, article_id, name, md, digest):
    f = client.files.create(file=(name, md.encode()), purpose="assistants")
    client.vector_stores.files.create_and_poll(
        f.id, vector_store_id=vs_id, attributes={"article_id": article_id, "hash": digest}, chunking_strategy=CHUNKING
    )


def delete_file(client, vs_id, file_id):
    client.vector_stores.files.delete(file_id, vector_store_id=vs_id)
    client.files.delete(file_id)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for noisy in ("httpx", "httpx2", "openai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    limit = int(os.getenv("MAX_ARTICLES", "0")) or None
    client = OpenAI()

    articles = fetch_articles(limit)
    OUT_DIR.mkdir(exist_ok=True)
    docs, mds, names = {}, {}, {}
    for a in articles:
        aid = str(a["id"])
        md = to_markdown(a)
        names[aid] = get_slug_from_url(a) + ".md"
        mds[aid] = md
        docs[aid] = hashlib.sha256(md.encode()).hexdigest()
        (OUT_DIR / names[aid]).write_text(md, encoding="utf-8")
    log.info("scraped %d articles -> %s/", len(docs), OUT_DIR)

    vs = get_store(client)
    p = plan(docs, list_existing(client, vs.id))
    if limit:  # partial test run: articles outside the limit are not "removed"
        p["removed"] = []

    failed = []

    def push(aid):
        try:
            upload(client, vs.id, aid, names[aid], mds[aid], docs[aid])
        except Exception as e:  # keep going; report at the end
            log.error("upload failed for %s: %s", names[aid], e)
            failed.append(aid)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(push, p["added"] + p["updated"]))
    # Delete old versions only after the new ones are in.
    for fid in p["replaced"] + p["removed"]:
        delete_file(client, vs.id, fid)

    done = [i for i in p["added"] + p["updated"] if i not in failed]
    log.info("vector store %s (%s)", vs.name, vs.id)
    log.info("files uploaded: %d, est. chunks embedded: %d", len(done), sum(est_chunks(mds[i]) for i in done))
    log.info("RESULT added=%d updated=%d skipped=%d removed=%d failed=%d",
             len([i for i in p["added"] if i not in failed]), len([i for i in p["updated"] if i not in failed]),
             len(p["skipped"]), len(p["removed"]), len(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
