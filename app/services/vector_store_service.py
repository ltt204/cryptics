"""The only module that talks to OpenAI's vector store. OpenAI chunks and embeds files on upload."""
import math

from openai import OpenAI

from app import config
from app.models.article import MarkdownDocument, StoredDocument

CHUNKING_STRATEGY = {
    "type": "static",
    "static": {"max_chunk_size_tokens": config.CHUNK_MAX_TOKENS, "chunk_overlap_tokens": config.CHUNK_OVERLAP_TOKENS},
}


def estimate_chunk_count(content: str) -> int:
    """The API does not report chunk counts, so estimate from ~4 chars/token."""
    tokens = len(content) / 4
    step = config.CHUNK_MAX_TOKENS - config.CHUNK_OVERLAP_TOKENS
    return max(1, math.ceil((tokens - config.CHUNK_OVERLAP_TOKENS) / step))


class VectorStoreService:
    def __init__(self, client: OpenAI, store_name: str = config.VECTOR_STORE_NAME):
        self._client = client
        self._store_name = store_name
        self._store_id: str | None = None

    @property
    def store_id(self) -> str:
        if self._store_id is None:
            self._store_id = self.find_or_create_vector_store()
        return self._store_id

    def find_or_create_vector_store(self) -> str:
        for store in self._client.vector_stores.list(limit=100):
            if store.name == self._store_name:
                return store.id
        return self._client.vector_stores.create(name=self._store_name).id

    def list_stored_documents(self) -> list[StoredDocument]:
        return [
            StoredDocument(
                file_id=f.id,
                article_id=(f.attributes or {}).get("article_id"),
                content_hash=(f.attributes or {}).get("hash"),
                is_indexed=f.status == "completed",
            )
            for f in self._client.vector_stores.files.list(self.store_id, limit=100)
        ]

    def upload_document(self, document: MarkdownDocument) -> None:
        uploaded = self._client.files.create(file=(document.file_name, document.content.encode()), purpose="assistants")
        self._client.vector_stores.files.create_and_poll(
            uploaded.id,
            vector_store_id=self.store_id,
            attributes={"article_id": document.article_id, "hash": document.content_hash, "citation": document.article_url},
            chunking_strategy=CHUNKING_STRATEGY,
        )

    def delete_stored_document(self, file_id: str) -> None:
        self._client.vector_stores.files.delete(file_id, vector_store_id=self.store_id)
        self._client.files.delete(file_id)
