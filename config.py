import os
from dotenv import load_dotenv

load_dotenv()

# API Configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DUCKDUCKGO_API_URL = "https://api.duckduckgo.com/"

# Cost Configuration
DAILY_BUDGET = float(os.getenv("DAILY_BUDGET", 50.0))
MAX_TOKENS_PER_QUERY = int(os.getenv("MAX_TOKENS_PER_QUERY", 1000))

# Model Configuration
MODELS = {
    "cheap": {
        "name": "gpt-3.5-turbo", 
        "cost_per_1k": 0.0015,
        "max_tokens": 4000
    },
    "balanced": {
        "name": "gpt-4o-mini",
        "cost_per_1k": 0.00015,
        "max_tokens": 8000
    }
}

# Database Configuration
DATABASE_PATH = "data/agent.db"
LOG_PATH = "data/agent.log"

# Security Configuration
ALLOWED_FILE_EXTENSIONS = [".txt", ".md", ".csv"]
MAX_FILE_SIZE = 1024 * 1024  # 1MB
ALLOWED_DIRECTORY = os.path.abspath("data/files")