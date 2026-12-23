"""One sync run: scrape -> convert -> compare with the vector store -> upload only the difference."""
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from app import config
from app.models.article import MarkdownDocument, StoredDocument, SyncPlan, SyncReport
from app.services.markdown_service import convert_article_to_document
from app.services.scraper_service import ScraperService
from app.services.vector_store_service import VectorStoreService, estimate_chunk_count

log = logging.getLogger("sync")


def build_sync_plan(documents: list[MarkdownDocument], stored: list[StoredDocument]) -> SyncPlan:
    """Compare freshly scraped documents with the files already in the vector store.

    The vector store is the only memory between runs: each stored file carries its
    article id and content hash, so an unchanged hash means "skip".
    """
    indexed = {s.article_id: s for s in stored if s.is_indexed}
    scraped_ids = {d.article_id for d in documents}
    to_add = [d for d in documents if d.article_id not in indexed]
    to_update = [d for d in documents if d.article_id in indexed and indexed[d.article_id].content_hash != d.content_hash]
    unchanged = [d for d in documents if d.article_id in indexed and indexed[d.article_id].content_hash == d.content_hash]
    return SyncPlan(
        to_add=to_add,
        to_update=to_update,
        unchanged=unchanged,
        replaced_file_ids=[indexed[d.article_id].file_id for d in to_update] + [s.file_id for s in stored if not s.is_indexed],
        removed_file_ids=[s.file_id for s in indexed.values() if s.article_id not in scraped_ids],
    )


class SyncService:
    def __init__(self, scraper: ScraperService, store: VectorStoreService, output_dir: Path = config.OUTPUT_DIR,
                 max_articles: int | None = config.MAX_ARTICLES):
        self._scraper = scraper
        self._store = store
        self._output_dir = output_dir
        self._max_articles = max_articles

    def run(self) -> SyncReport:
        """Scrape, compare with the vector store, and upload only new/changed articles."""
        
        # Scrape and convert the latest articles to MarkdownDocument objects.
        latest_articles = self._scraper.fetch_published_articles(self._max_articles)
        latest_documents = [convert_article_to_document(a) for a in latest_articles]
        self._save_markdown_files(latest_documents)
        log.info("scraped %d articles -> %s/", len(latest_documents), self._output_dir)

        # Get the current state of the vector store and consider what to add, update, skip, or remove.
        plan = build_sync_plan(latest_documents, self._store.list_stored_documents())
        if self._max_articles:  # partial test run: articles outside the limit are not "removed"
            plan = replace(plan, removed_file_ids=[])

        to_upload = plan.to_add + plan.to_update
        failed_ids = self._upload_all(to_upload)
        # Delete old versions only after the new ones are in.
        for file_id in plan.replaced_file_ids + plan.removed_file_ids:
            if file_id not in failed_ids:  # don't delete the old version if the new one failed to upload
                self._store.delete_stored_document(file_id)

        uploaded = [d for d in to_upload if d.article_id not in failed_ids]
        return SyncReport(
            added=len([d for d in plan.to_add if d.article_id not in failed_ids]),
            updated=len([d for d in plan.to_update if d.article_id not in failed_ids]),
            skipped=len(plan.unchanged),
            removed=len(plan.removed_file_ids),
            failed=len(failed_ids),
            estimated_chunks=sum(estimate_chunk_count(d.content) for d in uploaded),
        )

    def _save_markdown_files(self, documents: list[MarkdownDocument]) -> None:
        """Saves the Markdown content of each document to a local file."""
        self._output_dir.mkdir(exist_ok=True)
        for document in documents:
            (self._output_dir / document.file_name).write_text(document.content, encoding="utf-8")

    def _upload_all(self, documents: list[MarkdownDocument]) -> set[str]:
        """Uploads in parallel; returns the article ids that failed (a failure does not stop the others)."""
        with ThreadPoolExecutor(config.UPLOAD_WORKERS) as pool:
            results = list(pool.map(self._try_upload, documents))
        return {article_id for article_id, ok in results if not ok}

    def _try_upload(self, document: MarkdownDocument) -> tuple[str, bool]:
        try:
            self._store.upload_document(document)
            return document.article_id, True
        except Exception as error:
            log.error("upload failed for %s: %s", document.file_name, error)
            return document.article_id, False
