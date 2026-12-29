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
    github_token: str
    github_repository: str
    github_branch: str
    github_reports_path: str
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
        return cls(
            root=root,
            news_feeds=feeds,
            news_pages=pages,
            ollama_url=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/"),
            ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            line_channel_access_token=os.getenv("LINE_CHANNEL_ACCESS_TOKEN", ""),
            github_token=os.getenv("GITHUB_TOKEN", ""),
            github_repository=os.getenv("GITHUB_REPOSITORY", ""),
            github_branch=os.getenv("GITHUB_BRANCH", "main"),
            github_reports_path=os.getenv("GITHUB_REPORTS_PATH", "reports").strip("/"),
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
