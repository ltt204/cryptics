"""Fetch help-center articles from the public Zendesk API and convert them to Markdown."""
import re
import string
from typing import List

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

API = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json?per_page=100"




def fetch_articles(limit=None) -> List[dict]:
    """All published articles, following Zendesk pagination."""
    url: string = API
    out: List[dict] = []

    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))
        while url:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            data = r.json()
            for article in data["articles"]: 
                if not article["draft"]:
                    out.append(article)
            url = data["next_page"]
            if limit and len(out) >= limit:
                return out[:limit]
    return out


def get_slug_from_url(article) -> string:
    """Last URL segment, e.g. '123-How-to-x'. Starts with the id so it is unique."""
    return article["html_url"].rstrip("/").rsplit("/", 1)[-1]


def to_markdown(article) -> string:
    """Title + 'Article URL:' line (so the bot can cite it) + body. Relative links, headings and code blocks are kept."""
    soup = BeautifulSoup(article["body"] or "", "html.parser")
    for t in soup(["script", "style"]):  # markdownify keeps their text, so drop them first
        t.decompose()
    body = markdownify(str(soup), heading_style="ATX")
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return f"# {article['title']}\n\nArticle URL: {article['html_url']}\n\n{body}\n"
