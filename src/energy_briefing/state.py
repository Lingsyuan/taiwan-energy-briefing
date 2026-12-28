import sqlite3
from pathlib import Path

from energy_briefing.models import SourceItem


class ItemState:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS seen_items (url TEXT PRIMARY KEY, first_seen TEXT NOT NULL)"
        )

    def contains(self, item: SourceItem) -> bool:
        result = self.connection.execute(
            "SELECT 1 FROM seen_items WHERE url = ?", (item.key,)
        ).fetchone()
        return result is not None

    def add(self, items: list[SourceItem], first_seen: str) -> None:
        self.connection.executemany(
            "INSERT OR IGNORE INTO seen_items (url, first_seen) VALUES (?, ?)",
            [(item.key, first_seen) for item in items],
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()