"""Ask the bot from the terminal: python -m app.ask "How do I add a YouTube video?" """
import sys

from openai import OpenAI

from app.services.assistant_service import AssistantService
from app.services.vector_store_service import VectorStoreService

if __name__ == "__main__":
    client = OpenAI()
    print(AssistantService(client, VectorStoreService(client)).answer(sys.argv[1]))
