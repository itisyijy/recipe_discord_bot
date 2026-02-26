"""Application configuration loading."""

from dataclasses import dataclass
import os
from typing import Optional

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    """Runtime configuration for the bot."""

    discord_token: str
    gemini_api_key: str
    db_path: str = "inventory.db"
    gemini_model: str = "gemini-1.5-flash"
    allowed_channel_id: Optional[int] = None
    allowed_channel_id_raw: str = ""


def _parse_optional_int(raw: str) -> Optional[int]:
    token = raw.strip()
    if not token:
        return None
    if not token.isdigit():
        return None
    value = int(token)
    if value <= 0:
        return None
    return value


def load_config() -> Config:
    """Load environment variables (.env supported) into a typed config object."""
    load_dotenv()
    allowed_channel_raw = os.getenv("ALLOWED_CHANNEL_ID", "").strip()
    return Config(
        discord_token=os.getenv("DISCORD_TOKEN", "").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        db_path=os.getenv("DB_PATH", "inventory.db").strip() or "inventory.db",
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-1.5-flash").strip() or "gemini-1.5-flash",
        allowed_channel_id=_parse_optional_int(allowed_channel_raw),
        allowed_channel_id_raw=allowed_channel_raw,
    )


def validate_config(config: Config) -> list[str]:
    """Return warnings for optional/missing configuration."""
    warnings: list[str] = []
    if not config.discord_token:
        warnings.append("DISCORD_TOKEN is missing. Bot startup will fail until it is set.")
    if not config.gemini_api_key:
        warnings.append("GEMINI_API_KEY is missing. !추천 command will return a fallback message.")
    if config.allowed_channel_id_raw and config.allowed_channel_id is None:
        warnings.append("ALLOWED_CHANNEL_ID is invalid. It must be a positive integer channel ID.")
    return warnings
