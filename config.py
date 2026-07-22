import os
from pathlib import Path

from dotenv import load_dotenv


APP_DIR = Path(__file__).resolve().parent

ENV_FILE = APP_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE)


OPENAI_API_KEY = os.environ.get(
    "OPENAI_API_KEY",
    "",
).strip()

BASE_URL = os.environ.get(
    "OPENAI_BASE_URL",
    "",
).strip()

MODEL = os.environ.get(
    "OPENAI_MODEL",
    "gpt-4o",
).strip()


MAX_STEPS = int(
    os.environ.get("MAX_STEPS", "20")
)

MAX_PAGE_TEXT_LENGTH = int(
    os.environ.get("MAX_PAGE_TEXT_LENGTH", "6000")
)

MAX_LINKS_COUNT = int(
    os.environ.get("MAX_LINKS_COUNT", "60")
)


HISTORY_FILE = APP_DIR / "search_history.json"


SEARCH_ENGINES = {
    "DuckDuckGo": {
        "url": "https://duckduckgo.com/html/?q={query}",
        "description": "DuckDuckGo",
    },
    "Bing": {
        "url": "https://www.bing.com/search?q={query}",
        "description": "Microsoft Bing",
    },
    "Google": {
        "url": "https://www.google.com/search?q={query}",
        "description": "Google",
    },
}
