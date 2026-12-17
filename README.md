# Nova Core

An automated knowledge base synchronization pipeline powering an AI customer support assistant using Python, Zendesk API and Gemini File Search.

## Features

- Collects 30 public support articles and converts HTML to clean Markdown.
- Preserves headings, relative links, code blocks and source URLs.
- Uploads documents to Gemini File Search through the API.
- Detects new and updated articles using SHA-256 hashes.
- Runs daily through Docker and GitHub Actions.

## Setup

Requires Python 3.10+, Docker and a Gemini API key.

```bash
git clone https://github.com/TrananhKiet4/nova-core.git
cd nova-core
python -m venv .venv
```

Activate the virtual environment.

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux / macOS
source .venv/bin/activate
```

Install dependencies.

```bash
python -m pip install -r requirements.txt
```

Copy `.env.sample` to `.env` and configure `API_KEY` with your Gemini API key.

## Run Locally

For a new Gemini project, initialize the knowledge base once.

```bash
python scraper.py
python uploader.py --all
```

Run incremental synchronization or preview changes.

```bash
python main.py
python main.py --dry-run
```

## Docker

Use the API key associated with the initialized File Search Store.

```bash
docker build -t main.py .
docker run --rm --env-file .env main.py
```

The container runs once and exits with code 0 on success.

## Chunking Strategy

Each article is divided into chunks of up to 350 words with a
30-word overlap to preserve context. Every chunk includes the article
title and source URL for citations.

SHA-256 hashes identify changed chunks. Unchanged chunks are skipped,
and outdated chunks are removed after successful indexing.

## Daily Synchronization

GitHub Actions runs the Docker container daily at 00:15 UTC
(07:15 Vietnam time). Each execution logs added, updated and
skipped article counts. Execution logs are archived for 30 days.

[View daily job logs](https://github.com/TrananhKiet4/nova-core/actions/workflows/daily-sync.yml)

## Tests

```bash
python -m pytest -v
```

Eight unit tests cover Markdown conversion, chunking, change
detection, duplicate prevention and failed upload recovery.

## Assistant Demo

The assistant uses Gemini 3.5 Flash-Lite and Gemini File Search
to answer support questions with source citations.

**Sample question:** How do I add a YouTube video?

![OptiBot response with source citations](screenshots/chatbot-demo.jpg)
