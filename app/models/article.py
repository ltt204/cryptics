"""Plain data carried between layers. No logic here."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Article:
    """A published help-center article as returned by the Zendesk API."""
    id: str
    title: str
    url: str
    body_html: str


@dataclass(frozen=True)
class MarkdownDocument:
    """An article converted to Markdown, ready to be uploaded."""
    article_id: str
    file_name: str
    content: str
    content_hash: str  # sha256 of content; changes only when the article text changes


@dataclass(frozen=True)
class StoredDocument:
    """A file that already lives in the vector store."""
    file_id: str
    article_id: str | None
    content_hash: str | None
    is_indexed: bool  # False while processing or if indexing failed


@dataclass(frozen=True)
class SyncPlan:
    """What one run has to do, decided by comparing scraped documents with stored ones."""
    to_add: list[MarkdownDocument]
    to_update: list[MarkdownDocument]
    unchanged: list[MarkdownDocument]
    replaced_file_ids: list[str]  # old versions of updated articles, and files that failed to index
    removed_file_ids: list[str]   # articles that are no longer published


@dataclass(frozen=True)
class SyncReport:
    added: int
    updated: int
    skipped: int
    removed: int
    failed: int
    estimated_chunks: int

    def summary(self) -> str:
        return (f"RESULT added={self.added} updated={self.updated} skipped={self.skipped} "
                f"removed={self.removed} failed={self.failed}")
