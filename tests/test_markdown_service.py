from app.models.article import Article
from app.services.markdown_service import article_to_markdown, convert_article_to_document, file_name_from_url

ARTICLE = Article(
    id="12",
    title="T",
    url="https://h/hc/en-us/articles/12-Add-Video",
    body_html="<h2>Step</h2><p>See <a href='/hc/en-us/articles/5'>this</a></p><pre>code()</pre><style>x{}</style>",
)


def test_file_name_from_url_keeps_id_prefix_and_adds_extension():
    assert file_name_from_url(ARTICLE.url) == "12-Add-Video.md"
    assert file_name_from_url(ARTICLE.url + "/") == "12-Add-Video.md"


def test_markdown_keeps_structure_links_code_and_drops_style():
    md = article_to_markdown(ARTICLE)
    assert md.startswith("# T\n\nArticle URL: https://h/hc/en-us/articles/12-Add-Video")
    assert "## Step" in md and "(/hc/en-us/articles/5)" in md and "code()" in md and "x{}" not in md


def test_document_hash_changes_only_when_content_changes():
    same = convert_article_to_document(ARTICLE)
    assert same.content_hash == convert_article_to_document(ARTICLE).content_hash
    edited = Article(ARTICLE.id, ARTICLE.title, ARTICLE.url, ARTICLE.body_html + "<p>new</p>")
    assert convert_article_to_document(edited).content_hash != same.content_hash
