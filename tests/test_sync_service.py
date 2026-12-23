from app.models.article import Article, StoredDocument
from app.services.sync_service import SyncService


class FakeScraper:
    def __init__(self, articles):
        self.articles = articles

    def fetch_published_articles(self, limit=None):
        return self.articles[:limit] if limit else self.articles


class FakeStore:
    """In-memory stand-in for VectorStoreService."""

    def __init__(self, fail_for=()):
        self.files = {}
        self.fail_for = set(fail_for)

    def list_stored_documents(self):
        return list(self.files.values())

    def upload_document(self, document):
        if document.article_id in self.fail_for:
            raise RuntimeError("boom")
        self.files[f"file-{document.article_id}-{document.content_hash[:6]}"] = StoredDocument(
            f"file-{document.article_id}-{document.content_hash[:6]}", document.article_id, document.content_hash, True)

    def delete_stored_document(self, file_id):
        del self.files[file_id]


def article(i, body="x"):
    return Article(str(i), f"T{i}", f"https://h/articles/{i}-T{i}", f"<p>{body}</p>")


def run(tmp_path, articles, store, max_articles=None):
    return SyncService(FakeScraper(articles), store, tmp_path, max_articles).run()


def test_first_run_adds_all_and_second_run_skips_all(tmp_path):
    store, articles = FakeStore(), [article(1), article(2)]
    first = run(tmp_path, articles, store)
    assert (first.added, first.updated, first.skipped) == (2, 0, 0)
    assert (tmp_path / "1-T1.md").exists()
    second = run(tmp_path, articles, store)
    assert (second.added, second.updated, second.skipped) == (0, 0, 2)


def test_edited_article_is_updated_and_old_version_deleted(tmp_path):
    store = FakeStore()
    run(tmp_path, [article(1, "old")], store)
    report = run(tmp_path, [article(1, "new")], store)
    assert (report.updated, report.skipped) == (1, 0)
    assert len(store.files) == 1


def test_unpublished_article_is_removed_but_not_on_a_limited_run(tmp_path):
    store = FakeStore()
    run(tmp_path, [article(1), article(2)], store)
    limited = run(tmp_path, [article(1), article(2)], store, max_articles=1)
    assert limited.removed == 0 and len(store.files) == 2
    assert run(tmp_path, [article(1)], store).removed == 1


def test_failed_upload_is_counted_and_does_not_stop_the_others(tmp_path):
    report = run(tmp_path, [article(1), article(2)], FakeStore(fail_for={"1"}))
    assert (report.added, report.failed) == (1, 1)
