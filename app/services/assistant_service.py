"""Answers a question from the documents in the vector store."""
from openai import OpenAI

from app import config
from app.services.vector_store_service import VectorStoreService

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


class AssistantService:
    def __init__(self, client: OpenAI, store: VectorStoreService, model: str = config.ASSISTANT_MODEL):
        self._client = client
        self._store = store
        self._model = model

    def answer(self, question: str) -> str:
        response = self._client.responses.create(
            model=self._model,
            instructions=SYSTEM_PROMPT,
            input=question,
            tools=[{"type": "file_search", "vector_store_ids": [self._store.store_id]}],
        )
        return response.output_text
