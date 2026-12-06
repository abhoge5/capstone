import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30
CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")


def get_jwt_secret() -> str:
    secret = os.environ.get("JWT_SECRET_KEY", "")
    if len(secret) < 32 or secret == "generate-with-python-m-scripts-setup-local-secret":
        raise RuntimeError("Configure a strong JWT_SECRET_KEY; run python -m scripts.setup_local_secret locally.")
    return secret