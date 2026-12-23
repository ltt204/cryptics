from app.services.scraper_service import get_slug_from_url, to_markdown

A = {"title": "T", "html_url": "https://h/hc/en-us/articles/12-Add-Video", "draft": False,
     "body": "<h2>Step</h2><p>See <a href='/hc/en-us/articles/5'>this</a></p><pre>code()</pre><style>x{}</style>"}


def test_slug():
    assert get_slug_from_url(A) == "12-Add-Video"


def test_markdown_keeps_structure_and_url():
    md = to_markdown(A)
    assert md.startswith("# T\n\nArticle URL: https://h/hc/en-us/articles/12-Add-Video")
    assert "## Step" in md and "(/hc/en-us/articles/5)" in md and "code()" in md and "x{}" not in md
