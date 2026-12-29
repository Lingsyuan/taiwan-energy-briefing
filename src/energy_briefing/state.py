import json
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path

from energy_briefing.models import SourceItem


@dataclass(frozen=True)
class PreparedReport:
    report_date: str
    summary: str
    current_items: list[SourceItem]
    report_items: list[SourceItem]


class ItemState:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS seen_items (url TEXT PRIMARY KEY, first_seen TEXT NOT NULL)"
        )
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_report_items (
                report_date TEXT NOT NULL,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                source TEXT NOT NULL,
                category TEXT NOT NULL,
                published_at TEXT NOT NULL,
                description TEXT NOT NULL,
                PRIMARY KEY (report_date, url)
            )
            """
        )
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS prepared_reports (
                report_date TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                summary TEXT,
                current_items TEXT,
                report_items TEXT,
                error TEXT
            )
            """
        )
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS processed_line_webhook_events (
                event_id TEXT PRIMARY KEY,
                processed_at TEXT NOT NULL
            )
            """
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

    def first_seen_on(self, report_date: str) -> set[str]:
        rows = self.connection.execute(
            "SELECT url FROM seen_items WHERE first_seen LIKE ?", (report_date + "%",)
        )
        return {row[0] for row in rows}

    def report_items(self, report_date: str) -> list[SourceItem]:
        rows = self.connection.execute(
            """
            SELECT title, url, source, category, published_at, description
            FROM daily_report_items
            WHERE report_date = ?
            ORDER BY rowid
            """,
            (report_date,),
        )
        return [SourceItem(*row) for row in rows]

    def add_report_items(self, report_date: str, items: list[SourceItem]) -> None:
        self.connection.executemany(
            """
            INSERT OR IGNORE INTO daily_report_items
                (report_date, url, title, source, category, published_at, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    report_date,
                    item.key,
                    item.title,
                    item.source,
                    item.category,
                    item.published_at,
                    item.description,
                )
                for item in items
            ],
        )
        self.connection.commit()

    def begin_preparation(self, report_date: str) -> None:
        self.connection.execute(
            """
            INSERT INTO prepared_reports (report_date, status)
            VALUES (?, 'preparing')
            ON CONFLICT(report_date) DO UPDATE SET
                status = 'preparing',
                summary = NULL,
                current_items = NULL,
                report_items = NULL,
                error = NULL
            """,
            (report_date,),
        )
        self.connection.commit()

    def save_prepared_report(self, report: PreparedReport) -> None:
        self.connection.execute(
            """
            UPDATE prepared_reports
            SET status = 'ready', summary = ?, current_items = ?,
                report_items = ?, error = NULL
            WHERE report_date = ?
            """,
            (
                report.summary,
                json.dumps([asdict(item) for item in report.current_items], ensure_ascii=False),
                json.dumps([asdict(item) for item in report.report_items], ensure_ascii=False),
                report.report_date,
            ),
        )
        self.connection.commit()

    def preparation(self, report_date: str) -> tuple[str, str, PreparedReport | None] | None:
        row = self.connection.execute(
            """
            SELECT status, error, summary, current_items, report_items
            FROM prepared_reports WHERE report_date = ?
            """,
            (report_date,),
        ).fetchone()
        if row is None:
            return None
        status, error, summary, current_json, report_json = row
        if status not in {"ready", "sent"}:
            return status, error or "", None
        return (
            status,
            "",
            PreparedReport(
                report_date=report_date,
                summary=summary,
                current_items=[SourceItem(**item) for item in json.loads(current_json)],
                report_items=[SourceItem(**item) for item in json.loads(report_json)],
            ),
        )

    def latest_prepared_report(self) -> PreparedReport | None:
        row = self.connection.execute(
            """
            SELECT report_date, summary, current_items, report_items
            FROM prepared_reports
            WHERE status = 'sent'
              AND summary IS NOT NULL
              AND current_items IS NOT NULL
              AND report_items IS NOT NULL
            ORDER BY report_date DESC
            LIMIT 1
            """
        ).fetchone()
        if row is None:
            return None
        report_date, summary, current_json, report_json = row
        return PreparedReport(
            report_date=report_date,
            summary=summary,
            current_items=[SourceItem(**item) for item in json.loads(current_json)],
            report_items=[SourceItem(**item) for item in json.loads(report_json)],
        )

    def has_processed_webhook_event(self, event_id: str) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM processed_line_webhook_events WHERE event_id = ?",
            (event_id,),
        ).fetchone()
        return row is not None

    def mark_webhook_event_processed(self, event_id: str, processed_at: str) -> None:
        self.connection.execute(
            """
            INSERT OR IGNORE INTO processed_line_webhook_events (event_id, processed_at)
            VALUES (?, ?)
            """,
            (event_id, processed_at),
        )
        self.connection.commit()

    def mark_preparation_skipped(self, report_date: str) -> None:
        self.connection.execute(
            "UPDATE prepared_reports SET status = 'skipped' WHERE report_date = ?",
            (report_date,),
        )
        self.connection.commit()

    def mark_preparation_failed(self, report_date: str, error: str) -> None:
        self.connection.execute(
            "UPDATE prepared_reports SET status = 'failed', error = ? WHERE report_date = ?",
            (error, report_date),
        )
        self.connection.commit()

    def mark_preparation_sent(self, report_date: str) -> None:
        self.connection.execute(
            "UPDATE prepared_reports SET status = 'sent' WHERE report_date = ?",
            (report_date,),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()


def merge_report_items(
    existing: list[SourceItem], new_items: list[SourceItem]
) -> list[SourceItem]:
    merged = {item.key: item for item in existing}
    for item in new_items:
        merged.setdefault(item.key, item)
    return list(merged.values())