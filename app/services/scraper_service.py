"""Reads published articles from the public Zendesk help-center API."""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from app import config
from app.models.article import Article


class ScraperService:
    def __init__(self, articles_url: str = config.ZENDESK_ARTICLES_URL):
        self._articles_url = articles_url

    def fetch_published_articles(self, limit: int | None = None) -> list[Article]:
        """All published articles, following Zendesk pagination; stops early after `limit`."""
        articles: list[Article] = []
        retry = Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
        with requests.Session() as session:
            session.mount("https://", HTTPAdapter(max_retries=retry))
            url = self._articles_url
            while url:
                response = session.get(url, timeout=30)
                response.raise_for_status()
                page = response.json()
                for raw in page["articles"]:
                    if raw["draft"]:
                        continue
                    articles.append(Article(id=str(raw["id"]), title=raw["title"], url=raw["html_url"], body_html=raw["body"] or ""))
                    if limit and len(articles) >= limit:
                        return articles
                url = page["next_page"]
        return articles
