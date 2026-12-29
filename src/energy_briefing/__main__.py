import argparse
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from energy_briefing.analysis import summarize
from energy_briefing.collectors import collect_law_notices, collect_rss_feed, is_recent
from energy_briefing.config import Settings
from energy_briefing.line import broadcast_report
from energy_briefing.models import SourceItem
from energy_briefing.publisher import publish_pdf
from energy_briefing.report import create_pdf
from energy_briefing.state import ItemState


def _should_skip_duplicate_delivery(
    new_items: list[SourceItem], report_path: Path, dry_run: bool
) -> bool:
    return not dry_run and not new_items and report_path.exists()


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / ".env")
    settings = Settings.from_env(root)
    log_path = root / "logs" / "agent.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(log_path, encoding="utf-8"), logging.StreamHandler()],
    )
    parser = argparse.ArgumentParser(description="Build the Taiwan energy daily briefing.")
    parser.add_argument("--dry-run", action="store_true", help="Create a local PDF without publishing or sending it.")
    args = parser.parse_args()

    report_date = datetime.now(ZoneInfo("Asia/Taipei")).date().isoformat()
    collected = []
    successful_sources = 0
    try:
        collected.extend(collect_law_notices())
        successful_sources += 1
    except Exception:
        logging.exception("Failed to collect Ministry of Justice legal notices")

    if not settings.news_feeds:
        logging.warning("NEWS_FEEDS is empty; no news feeds will be checked")
    for feed_url in settings.news_feeds:
        try:
            collected.extend(collect_rss_feed(feed_url))
            successful_sources += 1
        except Exception:
            logging.exception("Failed to collect news feed: %s", feed_url)

    if not successful_sources:
        raise RuntimeError("All configured source collectors failed; refusing to publish an empty report.")

    unique_items = {item.key: item for item in collected if is_recent(item)}
    current_items = list(unique_items.values())
    state = ItemState(settings.database_path)
    new_items = [item for item in current_items if not state.contains(item)]
    logging.info("Collected %d recent items; %d are new", len(current_items), len(new_items))

    pdf_path = settings.reports_path / f"{report_date}.pdf"
    if _should_skip_duplicate_delivery(new_items, pdf_path, args.dry_run):
        logging.info(
            "No new items and today's report already exists; preserving it and skipping duplicate delivery"
        )
        state.close()
        return

    summary = summarize(new_items, settings.ollama_url, settings.ollama_model)
    create_pdf(pdf_path, report_date, summary, new_items)
    logging.info("Created PDF: %s", pdf_path)

    if args.dry_run:
        print(summary)
        state.close()
        return

    settings.validate_delivery()
    pdf_url = publish_pdf(
        pdf_path,
        report_date,
        settings.github_token,
        settings.github_repository,
        settings.github_branch,
        settings.github_reports_path,
    )
    broadcast_report(summary, pdf_url, settings.line_channel_access_token)
    state.add(current_items, datetime.now(ZoneInfo("Asia/Taipei")).isoformat())
    state.close()
    logging.info("Published report and sent LINE broadcast: %s", pdf_url)


if __name__ == "__main__":
    main()