from config import get_client


STORE_DISPLAY_NAME = "nova-core-knowledge"


def get_or_create_store(client):
    """Find an existing store or create a new one."""

    print("Checking existing File Search Stores...")

    stores = client.file_search_stores.list()

    for store in stores:
        if store.display_name == STORE_DISPLAY_NAME:
            print("Existing store found.")
            print(f"Display name: {store.display_name}")
            print(f"Store ID: {store.name}")
            return store

    print("Creating new File Search Store...")

    store = client.file_search_stores.create(
        config={
            "display_name": STORE_DISPLAY_NAME,
            "embedding_model": "models/gemini-embedding-2"
        }
    )

    print("File Search Store created successfully!")
    print(f"Display name: {store.display_name}")
    print(f"Store ID: {store.name}")

    return store


import hashlib
import io
import re
import sys
import time

from config import DATA_DIR


def split_article(path):
    """Split Markdown into overlapping chunks."""

    text = path.read_text(encoding="utf-8")
    title, source, body = text.split("\n\n", 2)

    if not source.startswith("Article URL: https://support.optisigns.com/"):
        raise ValueError(f"Invalid source: {path.name}")

    words = list(re.finditer(r"\S+", body))

    if not words:
        raise ValueError(f"Empty article: {path.name}")

    for start in range(0, len(words), 320):
        end = min(start + 350, len(words))

        section = body[
            words[start].start():words[end - 1].end()
        ]

        yield f"{title}\n\n{source}\n\n{section}\n"

        if end == len(words):
            break


def upload_chunk(client, store_name, name, data):
    """Upload a chunk and wait for processing."""

    operation = client.file_search_stores.upload_to_file_search_store(
        file_search_store_name=store_name,
        file=io.BytesIO(data),
        config={
            "display_name": name,
            "mime_type": "text/plain",
            "chunking_config": {
                "white_space_config": {
                    "max_tokens_per_chunk": 512,
                    "max_overlap_tokens": 0,
                }
            },
        },
    )

    deadline = time.monotonic() + 180

    while not operation.done:
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Upload timeout: {name}")

        time.sleep(2)
        operation = client.operations.get(operation)

    if operation.error:
        raise RuntimeError(f"{name}: {operation.error}")


def upload_articles(client, store, paths):
    """Upload new chunks and verify their status."""

    docs = client.file_search_stores.documents

    states = {
        doc.display_name: doc.state
        for doc in docs.list(parent=store.name)
    }

    expected = set()
    uploaded = 0

    for path in paths:
        print(f"\nProcessing: {path.name}")

        for i, chunk in enumerate(split_article(path), 1):
            data = chunk.encode("utf-8")

            digest = hashlib.sha256(data).hexdigest()[:16]

            name = f"{path.stem}-{i:03d}-{digest}.md"

            expected.add(name)

            if name in states:
                if states[name] == "STATE_FAILED":
                    raise RuntimeError(f"Failed document: {name}")

                print(f"Skipped: {name}")
                continue

            print(f"Uploading: {name}", flush=True)

            upload_chunk(client, store.name, name, data)

            uploaded += 1

    print("\nChecking embedding status...")

    for _ in range(30):
        states = {
            doc.display_name: doc.state
            for doc in docs.list(parent=store.name)
        }

        active = sum(
            states.get(name) == "STATE_ACTIVE"
            for name in expected
        )

        if active == len(expected):
            print("\n========== UPLOAD SUMMARY ==========")
            print(f"Source files ready: {len(paths)}")
            print(f"New chunks uploaded: {uploaded}")
            print(f"Skipped chunks: {len(expected) - uploaded}")
            print(f"Active app chunks: {active}/{len(expected)}")
            print("====================================")
            return

        if any(
            states.get(name) == "STATE_FAILED"
            for name in expected
        ):
            raise RuntimeError("Embedding failed.")

        time.sleep(2)

    raise TimeoutError(
        f"Active app chunks: {active}/{len(expected)}"
    )


def main():
    paths = [DATA_DIR / "360051014713.md"]

    if "--all" in sys.argv:
        paths = sorted(DATA_DIR.glob("*.md"))

        if len(paths) < 30:
            raise ValueError(
                "Expected at least 30 Markdown files."
            )

    client = get_client()
    store = get_or_create_store(client)

    upload_articles(client, store, paths)


if __name__ == "__main__":
    main()