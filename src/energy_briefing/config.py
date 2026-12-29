from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class Settings:
    root: Path
    news_feeds: tuple[str, ...]
    ollama_url: str
    ollama_model: str
    line_channel_access_token: str
    line_channel_secret: str
    github_token: str
    github_repository: str
    github_branch: str
    github_reports_path: str
    webhook_host: str
    webhook_port: int
    webhook_tls_cert_path: Path | None
    webhook_tls_key_path: Path | None
    database_path: Path
    reports_path: Path
    news_pages: tuple[str, ...] = ()

    @classmethod
    def from_env(cls, root: Path) -> "Settings":
        feeds = tuple(
            value.strip()
            for value in os.getenv("NEWS_FEEDS", "").split(";")
            if value.strip()
        )
        pages = tuple(
            value.strip()
            for value in os.getenv("NEWS_PAGES", "").split(";")
            if value.strip()
        )
        cert_path = os.getenv("WEBHOOK_TLS_CERT_PATH", "").strip()
        key_path = os.getenv("WEBHOOK_TLS_KEY_PATH", "").strip()
        return cls(
            root=root,
            news_feeds=feeds,
            news_pages=pages,
            ollama_url=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/"),
            ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            line_channel_access_token=os.getenv("LINE_CHANNEL_ACCESS_TOKEN", ""),
            line_channel_secret=os.getenv("LINE_CHANNEL_SECRET", ""),
            github_token=os.getenv("GITHUB_TOKEN", ""),
            github_repository=os.getenv("GITHUB_REPOSITORY", ""),
            github_branch=os.getenv("GITHUB_BRANCH", "main"),
            github_reports_path=os.getenv("GITHUB_REPORTS_PATH", "reports").strip("/"),
            webhook_host=os.getenv("WEBHOOK_HOST", "0.0.0.0"),
            webhook_port=int(os.getenv("WEBHOOK_PORT", "8443")),
            webhook_tls_cert_path=_configured_path(root, cert_path),
            webhook_tls_key_path=_configured_path(root, key_path),
            database_path=root / "data" / "seen.sqlite3",
            reports_path=root / "reports",
        )

    def validate_delivery(self) -> None:
        missing = []
        if not self.line_channel_access_token:
            missing.append("LINE_CHANNEL_ACCESS_TOKEN")
        if not self.github_token:
            missing.append("GITHUB_TOKEN")
        if not self.github_repository or "/" not in self.github_repository:
            missing.append("GITHUB_REPOSITORY (owner/repository)")
        if missing:
            raise RuntimeError("Missing required settings: " + ", ".join(missing))

    def validate_line_delivery(self) -> None:
        if not self.line_channel_access_token:
            raise RuntimeError(
                "Missing required settings: LINE_CHANNEL_ACCESS_TOKEN"
            )

    def validate_webhook(self) -> None:
        missing = []
        if not self.line_channel_access_token:
            missing.append("LINE_CHANNEL_ACCESS_TOKEN")
        if not self.line_channel_secret:
            missing.append("LINE_CHANNEL_SECRET")
        if not self.github_repository or "/" not in self.github_repository:
            missing.append("GITHUB_REPOSITORY (owner/repository)")
        if self.webhook_tls_cert_path is None:
            missing.append("WEBHOOK_TLS_CERT_PATH")
        elif not self.webhook_tls_cert_path.is_file():
            raise RuntimeError(
                f"Webhook TLS certificate not found: {self.webhook_tls_cert_path}"
            )
        if self.webhook_tls_key_path is None:
            missing.append("WEBHOOK_TLS_KEY_PATH")
        elif not self.webhook_tls_key_path.is_file():
            raise RuntimeError(f"Webhook TLS key not found: {self.webhook_tls_key_path}")
        if not 1 <= self.webhook_port <= 65535:
            raise RuntimeError("WEBHOOK_PORT must be between 1 and 65535.")
        if missing:
            raise RuntimeError("Missing required webhook settings: " + ", ".join(missing))


def _configured_path(root: Path, value: str) -> Path | None:
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.is_absolute() else root / path