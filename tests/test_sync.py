from unittest.mock import Mock, patch

import pytest

import main
from scraper import to_markdown
from uploader import split_article


@pytest.fixture
def article(tmp_path):
    path = tmp_path / "123.md"

    body = " ".join(str(i) for i in range(400))

    path.write_text(
        "# Demo\n\n"
        "Article URL: https://support.optisigns.com/123\n\n"
        + body,
        encoding="utf-8",
    )

    return path


def test_markdown():
    text = to_markdown({
        "title": "Demo",
        "html_url": "https://support.optisigns.com/123",
        "body": (
            '<nav>Menu</nav><div class="ads">Promo</div>'
            '<h2>Setup</h2><a href="/guide">Guide</a>'
            '<pre><code>print(42)</code></pre>'
        ),
    })

    assert "## Setup" in text
    assert "[Guide](/guide)" in text
    assert "```" in text
    assert "print(42)" in text
    assert "Menu" not in text
    assert "Promo" not in text


def test_chunk_overlap(article):
    first, second = split_article(article)

    for chunk in (first, second):
        assert "Article URL: https://support.optisigns.com/123" in chunk

    assert first.split()[-30:] == second.split("\n\n", 2)[2].split()[:30]


@pytest.mark.parametrize(
    "status",
    ["added", "updated", "skipped"]
)
def test_plan(article, status):
    existing = {}

    if status != "added":
        existing["123"] = main.chunk_names(article)

    if status == "updated":
        with article.open("a", encoding="utf-8") as file:
            file.write(" changed")

    result = main.plan_changes([article], existing)

    assert result[status] == [article]
    assert sum(map(len, result.values())) == 1


def test_skip_unchanged(article):
    existing = {
        "123": main.chunk_names(article)
    }

    groups = main.plan_changes([article], existing)

    with patch("main.upload_articles") as upload:
        main.sync(Mock(), Mock(), existing, groups)

        upload.assert_not_called()


def test_remove_only_old_chunk(article):
    client = Mock()

    docs = client.file_search_stores.documents

    current = main.chunk_names(article)

    existing = {
        "123": current | {"old.md"}
    }

    docs.list.return_value = [
        Mock(display_name="old.md"),
        Mock(display_name=next(iter(current))),
        Mock(display_name="other.md"),
    ]

    old = docs.list.return_value[0]

    groups = main.plan_changes([article], existing)

    with patch("main.upload_articles") as upload:
        main.sync(client, Mock(), existing, groups)

        upload.assert_called_once()

    docs.delete.assert_called_once_with(
        name=old.name,
        config={"force": True}
    )


def test_failed_upload_keeps_old_chunk(article):
    client = Mock()

    existing = {
        "123": {"old.md"}
    }

    groups = main.plan_changes([article], existing)

    docs = client.file_search_stores.documents

    docs.list.return_value = [
        Mock(display_name="old.md")
    ]

    with patch(
        "main.upload_articles",
        side_effect=TimeoutError
    ):
        with pytest.raises(TimeoutError):
            main.sync(client, Mock(), existing, groups)

    docs.delete.assert_not_called()


@pytest.mark.parametrize("dry_run", [True, False])
def test_first_run_without_store(article, dry_run):
    client = Mock()

    client.file_search_stores.list.return_value = []

    args = ["main.py", "--dry-run"] if dry_run else ["main.py"]

    with (
        patch("sys.argv", args),
        patch("main.get_client", return_value=client),
        patch("main.scrape", return_value=[article]),
        patch("main.get_or_create_store") as create,
        patch("main.upload_articles") as upload,
    ):
        main.main()

    if dry_run:
        create.assert_not_called()
        upload.assert_not_called()
    else:
        create.assert_called_once_with(client)

        upload.assert_called_once_with(
            client,
            create.return_value,
            [article]
        )