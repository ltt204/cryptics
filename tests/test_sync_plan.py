from app.models.article import MarkdownDocument, StoredDocument
from app.services.sync_service import build_sync_plan


def doc(article_id, article_url, content_hash):
    return MarkdownDocument(article_id, article_url, f"{article_id}.md", "text", content_hash)


def stored(file_id, article_id, content_hash, is_indexed=True):
    return StoredDocument(file_id, article_id, content_hash, is_indexed)


def test_plan_classifies_added_updated_unchanged_removed():
    documents = [doc("1", "https://example.com/1", "a"), doc("2", "https://example.com/2", "b2"), doc("3", "https://example.com/3", "c")]
    existing = [stored("f1", "1", "a"), stored("f2", "2", "b1"), stored("f9", "9", "z")]
    plan = build_sync_plan(documents, existing)
    assert [d.article_id for d in plan.to_add] == ["3"]
    assert [d.article_id for d in plan.to_update] == ["2"]
    assert [d.article_id for d in plan.unchanged] == ["1"]
    assert plan.removed_file_ids == ["f9"]
    assert plan.replaced_file_ids == ["f2"]


def test_second_run_with_nothing_changed_skips_everything():
    plan = build_sync_plan([doc("1", "https://example.com/1", "a"), doc("2", "https://example.com/2", "b")], [stored("f1", "1", "a"), stored("f2", "2", "b")])
    assert len(plan.unchanged) == 2
    assert not (plan.to_add or plan.to_update or plan.removed_file_ids or plan.replaced_file_ids)


def test_file_that_failed_indexing_is_uploaded_again_and_deleted():
    plan = build_sync_plan([doc("1","https://example.com/1", "a")], [stored("f1", "1", "a", is_indexed=False)])
    assert [d.article_id for d in plan.to_add] == ["1"]
    assert plan.replaced_file_ids == ["f1"]
