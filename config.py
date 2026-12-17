import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("API_KEY")


def get_client():
    if not API_KEY:
        raise ValueError("API_KEY is missing in .env")

    return genai.Client(api_key=API_KEY)


def test_connection():
    try:
        client = get_client()

        stores = list(client.file_search_stores.list())

        print("Gemini API connection successful!")
        print(f"Total File Search Stores: {len(stores)}")

        for store in stores:
            print(f"- {store.display_name}")

    except errors.APIError as error:
        print(f"Gemini API error: {error.code}")

    except Exception as error:
        print(f"Connection failed: {type(error).__name__}")


if __name__ == "__main__":
    test_connection()