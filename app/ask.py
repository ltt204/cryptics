"""Ask the bot a question from the terminal: python ask.py "How do I add a YouTube video?" """
import os
import sys

from openai import OpenAI

from app.main import STORE_NAME, get_store

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""

client = OpenAI()
r = client.responses.create(
    model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
    instructions=SYSTEM_PROMPT,
    input=sys.argv[1],
    tools=[{"type": "file_search", "vector_store_ids": [get_store(client).id]}],
)
print(r.output_text)
