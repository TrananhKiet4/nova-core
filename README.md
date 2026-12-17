# Nova Core

Nova Core syncs 30 OptiSigns support articles from Zendesk to Gemini File Search. OptiBot runs separately in Google AI Studio.

**Setup** — In the repository root, copy `.env.sample` to `.env` and set `API_KEY` to your Gemini API key. The first sync creates the `nova-core-knowledge` store if needed.

**Docker** — The container runs once and exits with code 0 on success.

```sh
docker build -t main.py .
docker run --rm --env-file .env main.py
```

**Local run and tests** — Use Python 3.11 in a virtual environment.

```sh
python -m pip install -r requirements.txt
python main.py
python -m pytest -q
```

**Sync strategy** — Each Markdown chunk includes the title, source URL and up to 350 words. Adjacent chunks share 30 words to preserve context. SHA-256 hashes identify changes. The job uploads only new or changed chunks and verifies them before removing outdated versions. Use `python main.py --dry-run` to preview changes.

**[Daily job logs](https://github.com/TrananhKiet4/nova-core/actions/workflows/daily-sync.yml)** — GitHub Actions runs at 00:15 UTC daily using the `API_KEY` repository secret. Each run reports added, updated and skipped articles.

**Demo** — How do I add a YouTube video?

[<img src="screenshots/chatbot-demo.jpg" width="480" alt="OptiBot shows how to add a YouTube video and cites the source article">](screenshots/chatbot-demo.jpg)
