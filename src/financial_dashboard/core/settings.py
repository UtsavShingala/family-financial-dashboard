"""Runtime settings, read once from the environment / repo-root .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# src/financial_dashboard/core/settings.py -> repo root is three levels up
_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str | None = None
    data_dir: Path = Field(default=_REPO_ROOT / "data")
    config_dir: Path = Field(default=_REPO_ROOT / "config")

    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_api_key: str = ""
    llm_max_calls_per_day: int = 150  # hard ceiling across all models; regex still runs beyond it
    llm_timeout_seconds: float = 60.0
    llm_max_input_chars: int = 9000  # ~2,300 tokens of filing text per call
    # the co-pilot's optional summary sentence. Off even with a key: its lines hold the family's
    # numbers, and turning this on sends them to the provider above
    copilot_llm: bool = False
    copilot_model: str = "openai/gpt-4o-mini"

    # dashboard login: one shared family password. Empty = open (local development only)
    family_password: str = ""
    jwt_secret: str = ""
    session_days: int = 30

    # a second home for the nightly database dump: an external drive, or a folder a sync client
    # uploads. Empty = backups stay only on this disk.
    backup_copy_dir: str = ""

    tz: str = "Asia/Kolkata"
    log_level: str = "INFO"

    # polite client identity for exchange endpoints
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0 Safari/537.36"
    )
    http_timeout_seconds: float = 30.0
    http_max_retries: int = 3

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_key.strip())

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def out_dir(self) -> Path:
        return self.data_dir / "out"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    # relative DATA_DIR / CONFIG_DIR are relative to the repo root, not the shell's cwd
    if not s.data_dir.is_absolute():
        s.data_dir = (_REPO_ROOT / s.data_dir).resolve()
    if not s.config_dir.is_absolute():
        s.config_dir = (_REPO_ROOT / s.config_dir).resolve()
    for d in (s.raw_dir, s.out_dir):
        d.mkdir(parents=True, exist_ok=True)
    return s


settings = get_settings()
