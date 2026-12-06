import os
from pathlib import Path
import secrets

from dotenv import dotenv_values, set_key


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def main() -> None:
    if os.environ.get("JWT_SECRET_KEY"):
        print("JWT signing secret is provided by the environment.")
        return
    if not ENV_PATH.exists():
        descriptor = os.open(ENV_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
    existing = dotenv_values(ENV_PATH).get("JWT_SECRET_KEY")
    if existing and existing != "generate-with-python-m-scripts-setup-local-secret":
        print("JWT signing secret already exists; it was not changed.")
        return
    set_key(str(ENV_PATH), "JWT_SECRET_KEY", secrets.token_urlsafe(48))
    print("Created a local JWT signing secret in the ignored .env file.")


if __name__ == "__main__":
    main()