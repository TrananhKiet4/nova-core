FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt

COPY config.py scraper.py uploader.py main.py ./

RUN mkdir -p /app/data

ENTRYPOINT ["python", "main.py"]