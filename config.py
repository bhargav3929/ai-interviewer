import os

from dotenv import load_dotenv

load_dotenv(".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
BEY_API_KEY = os.getenv("BEY_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")

if not GROQ_API_KEY:
    raise ValueError(
        "GROQ_API_KEY is missing. Copy .env.example to .env and paste your free key from console.groq.com."
    )
