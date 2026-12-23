"""Fetch help-center articles from the public Zendesk API and convert them to Markdown."""
import re

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

API = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json?per_page=100"

_session = requests.Session()
_session.mount("https://", HTTPAdapter(max_retries=Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))


def fetch_articles(limit=None):
    """All published articles, following Zendesk pagination."""
    url, out = API, []
    while url:
        r = _session.get(url, timeout=30)
        r.raise_for_status()
        data = r.json()
        out += [a for a in data["articles"] if not a["draft"]]
        url = data["next_page"]
        if limit and len(out) >= limit:
            return out[:limit]
    return out


def slug(article):
    """Last URL segment, e.g. '123-How-to-x'. Starts with the id so it is unique."""
    return article["html_url"].rstrip("/").rsplit("/", 1)[-1]


def to_markdown(article):
    """Title + 'Article URL:' line (so the bot can cite it) + body. Relative links, headings and code blocks are kept."""
    soup = BeautifulSoup(article["body"] or "", "html.parser")
    for t in soup(["script", "style"]):  # markdownify keeps their text, so drop them first
        t.decompose()
    body = markdownify(str(soup), heading_style="ATX")
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return f"# {article['title']}\n\nArticle URL: {article['html_url']}\n\n{body}\n"
