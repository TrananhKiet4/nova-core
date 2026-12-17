import argparse
import re
from collections import defaultdict
from hashlib import sha256

from config import get_client
from scraper import scrape
from uploader import (
    STORE_DISPLAY_NAME,
    get_or_create_store,
    split_article,
    upload_articles,
)


def read_store(client):
    """Load existing documents from Gemini File Search."""

    stores = [
        s for s in client.file_search_stores.list()
        if s.display_name == STORE_DISPLAY_NAME
    ]

    # Handle first-time initialization
    if not stores:
        return None, {}

    if len(stores) != 1:
        raise RuntimeError(
            f"Expected one store, found {len(stores)}"
        )

    store = stores[0]
    existing = defaultdict(set)

    docs = client.file_search_stores.documents.list(
        parent=store.name
    )

    for doc in docs:
        name = doc.display_name or ""

        match = re.fullmatch(
            r"(\d+)-\d{3,}-[a-f0-9]{16}\.md",
            name
        )

        if not match:
            continue

        if doc.state != "STATE_ACTIVE":
            raise RuntimeError(
                f"{name}: {doc.state}"
            )

        existing[match.group(1)].add(name)

    return store, existing


def chunk_names(path):
    """Generate chunk names using SHA-256."""

    names = set()

    for i, chunk in enumerate(split_article(path), 1):
        digest = sha256(
            chunk.encode("utf-8")
        ).hexdigest()[:16]

        name = f"{path.stem}-{i:03d}-{digest}.md"

        names.add(name)

    return names


def plan_changes(paths, existing):
    """Detect new, updated and unchanged articles."""

    groups = {
        "added": [],
        "updated": [],
        "skipped": []
    }

    for path in paths:
        before = existing.get(path.stem, set())
        after = chunk_names(path)

        if not before:
            status = "added"

        elif before != after:
            status = "updated"

        else:
            status = "skipped"

        groups[status].append(path)

        if status != "skipped":
            print(f"{status}: {path.name}")

    return groups


def sync(client, store, existing, groups):
    """Upload changed articles and remove outdated chunks."""

    changed = groups["added"] + groups["updated"]

    if not changed:
        print("No changes. Nothing to upload.")
        return

    stale = set()

    for path in groups["updated"]:
        stale.update(
            existing[path.stem] - chunk_names(path)
        )

    # Upload and verify new chunks first
    upload_articles(client, store, changed)

    # Remove outdated chunks after successful upload
    if stale:
        docs = client.file_search_stores.documents

        old_docs = [
            doc for doc in docs.list(parent=store.name)
            if doc.display_name in stale
        ]

        for doc in old_docs:
            docs.delete(
                name=doc.name,
                config={"force": True}
            )

            print("Removed old chunk:", doc.display_name)


def main():
    """Run the daily synchronization pipeline."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying the file search store."
    )

    args = parser.parse_args()

    client = get_client()

    store, existing = read_store(client)

    paths = scrape()

    groups = plan_changes(paths, existing)

    if not args.dry_run:
        # Automatically create the store on the first run
        if store is None:
            store = get_or_create_store(client)

        sync(client, store, existing, groups)

    print(
        "\n=== DRY RUN ==="
        if args.dry_run
        else "\n=== SYNC COMPLETE ==="
    )

    print("Store:", STORE_DISPLAY_NAME)
    print("Articles checked:", len(paths))

    for status, articles in groups.items():
        print(f"{status}: {len(articles)}")


if __name__ == "__main__":
    main()