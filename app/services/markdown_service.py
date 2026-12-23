"""Turns an article into a Markdown document."""
import hashlib
import re

from bs4 import BeautifulSoup
from markdownify import markdownify

from app.models.article import Article, MarkdownDocument


def file_name_from_url(article_url: str) -> str:
    """'https://x/articles/123-How-to-x' -> '123-How-to-x.md'. The id prefix keeps names unique."""
    return article_url.rstrip("/").rsplit("/", 1)[-1] + ".md"


def article_to_markdown(article: Article) -> str:
    """Title + 'Article URL:' line (so the bot can cite it) + body. Relative links, headings and code blocks are kept."""
    soup = BeautifulSoup(article.body_html, "html.parser")
    for tag in soup(["script", "style"]):  # markdownify keeps their text, so drop them first
        tag.decompose()
    body = markdownify(str(soup), heading_style="ATX")
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return f"# {article.title}\n\nArticle URL: {article.url}\n\n{body}\n"


def convert_article_to_document(article: Article) -> MarkdownDocument:
    content = article_to_markdown(article)
    return MarkdownDocument(
        article_id=article.id,
        file_name=file_name_from_url(article.url),
        content=content,
        content_hash=hashlib.sha256(content.encode()).hexdigest(),
    )
