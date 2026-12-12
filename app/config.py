import os
from dotenv import load_dotenv

load_dotenv()

MODEL_NAME = os.getenv("MODEL_NAME", "gemini-4-hydrogen")
RECURSION_LIMIT = 25
MAX_CONCURRENCY = 3


def validate_config():
    for name in ("GOOGLE_API_KEY", "TAVILY_API_KEY"):
        if not os.getenv(name):
            raise ValueError(f"Missing {name}. Set it in your .env file.")
