"""All settings come from environment variables (see .env.example)."""
import os
from pathlib import Path


def _load_dotenv() -> None:
    env = Path.cwd() / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"'))


_load_dotenv()
ROOT = Path(os.getenv("TWIGGY_ROOT", Path.cwd()))


def _flag(name: str, default: str) -> bool:
    return os.getenv(name, default).lower() in ("1", "true", "yes")


def database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        if os.getenv("RENDER"):
            raise RuntimeError("DATABASE_URL is required in deployment (use Neon or Supabase Postgres).")
        return f"sqlite:///{ROOT / 'twiggy_local.db'}"
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


HIGH_VALUE_LIMIT = 2000
CONFIRMATION_TTL = int(os.getenv("CONFIRMATION_TTL_SECONDS", "600"))
TOKEN_TTL = int(os.getenv("TOKEN_TTL_DAYS", "45")) * 86400
SIM_INTERVAL = float(os.getenv("SIM_INTERVAL_SECONDS", "20"))
SIM_ENABLED = _flag("SIM_ENABLED", "true")
TEST_HOOKS = _flag("ENABLE_TEST_HOOKS", "true")
EVAL_TOKEN_ENABLED = _flag("EVAL_TOKEN_ENABLED", "true")
EVAL_TOKEN_PER_MINUTE = int(os.getenv("EVAL_TOKEN_PER_MINUTE", "60"))  # per client address
EVAL_TOKEN_TOTAL_PER_MINUTE = int(os.getenv("EVAL_TOKEN_TOTAL_PER_MINUTE", "200"))  # all clients together
# Off by default: the dataset's is_open flag is authoritative and automated tests run at any hour.
ENFORCE_OPEN_HOURS = _flag("ENFORCE_OPEN_HOURS", "false")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",")]
GENIE_MODEL = os.getenv("GENIE_MODEL", "claude-haiku-5-5")
# USD per million tokens. Used only for the cost estimate; set to your model's current price.
PRICE_IN = float(os.getenv("PRICE_INPUT_PER_MTOK", "0"))
PRICE_OUT = float(os.getenv("PRICE_OUTPUT_PER_MTOK", "0"))


def mcp_url() -> str:
    return os.getenv("MCP_URL") or f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp"
