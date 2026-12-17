"""Download 30 public help articles and convert them to Markdown."""

from pathlib import Path

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API = "https://support.optisigns.com/api/v2/help_center/en-us/articles"
YOUTUBE_ID = 360051014713
DATA_DIR = Path(__file__).resolve().parent / "data"


def fetch_json(session, url):
    response = session.get(url, timeout=(10, 45))
    response.raise_for_status()
    return response.json()


def to_markdown(article):
    soup = BeautifulSoup(article.get("body") or "", "html.parser")

    for tag in soup.select(
        "script, style, nav, [role=navigation], .ads, .advertisement"
    ):
        tag.decompose()

    body = markdownify(
        str(soup),
        heading_style="ATX",
        bullets="-"
    ).strip()

    if not body:
        return ""

    return (
        f"# {article['title']}\n\n"
        f"Article URL: {article['html_url']}\n\n"
        f"{body}\n"
    )


def scrape(limit=30):
    """Return only paths collected in this run."""

    DATA_DIR.mkdir(exist_ok=True)
    documents = {}

    retries = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504]
    )

    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=retries))

        # Include the reference for the required demo question.
        youtube = fetch_json(
            session,
            f"{API}/{YOUTUBE_ID}.json"
        )["article"]

        documents[YOUTUBE_ID] = to_markdown(youtube)

        if not documents[YOUTUBE_ID]:
            raise ValueError("The YouTube guide has no content.")

        url = f"{API}.json"

        while url and len(documents) < limit:
            page = fetch_json(session, url)

            for article in page["articles"]:
                article_id = article["id"]

                if article_id in documents or article.get("draft"):
                    continue

                text = to_markdown(article)

                if text:
                    documents[article_id] = text

                if len(documents) >= limit:
                    break

            url = page.get("next_page")

    if len(documents) < limit:
        raise RuntimeError(
            f"Found only {len(documents)} usable articles, "
            f"expected {limit}."
        )

    paths = []

    for article_id, text in documents.items():
        path = DATA_DIR / f"{article_id}.md"

        path.write_text(
            text,
            encoding="utf-8",
            newline="\n"
        )

        paths.append(path)

    print(f"Saved {len(paths)} Markdown files to data/")
    print(f"YouTube guide: data/{YOUTUBE_ID}.md")

    return paths


if __name__ == "__main__":
    scrape()