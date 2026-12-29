import argparse
import logging
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from energy_briefing.analysis import summarize
from energy_briefing.collectors import (
    collect_law_notices,
    collect_news_page,
    collect_rss_feed,
    is_recent,
    without_recruitment_notices,
)
from energy_briefing.config import Settings
from energy_briefing.line import broadcast_report, push_message
from energy_briefing.models import SourceItem
from energy_briefing.publisher import pdf_preview_url, pdf_raw_url, publish_pdf
from energy_briefing.report import create_pdf
from energy_briefing.state import ItemState, PreparedReport, merge_report_items

LINE_TEST_MESSAGE = (
    "這是一則台灣能源日報的單一好友測試訊息，用來確認 LINE 通知可正常送達。"
)


def _should_skip_duplicate_delivery(
    new_items: list[SourceItem], report_path: Path, dry_run: bool
) -> bool:
    return not dry_run and not new_items and report_path.exists()


def _collect_current_items(settings: Settings) -> list[SourceItem]:
    collected: list[SourceItem] = []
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

    for page_url in settings.news_pages:
        try:
            collected.extend(collect_news_page(page_url))
            successful_sources += 1
        except Exception:
            logging.exception("Failed to collect news page: %s", page_url)

    if not successful_sources:
        raise RuntimeError("All configured source collectors failed; refusing to publish an empty report.")

    unique_items = {
        item.key: item
        for item in without_recruitment_notices(collected)
        if is_recent(item)
    }
    return list(unique_items.values())


def _prepare_report(
    settings: Settings,
    state: ItemState,
    report_date: str,
    *,
    dry_run: bool,
) -> PreparedReport | None:
    if not dry_run:
        state.begin_preparation(report_date)
    try:
        current_items = _collect_current_items(settings)
        new_items = [item for item in current_items if not state.contains(item)]
        logging.info("Collected %d recent items; %d are new", len(current_items), len(new_items))

        pdf_path = settings.reports_path / f"{report_date}.pdf"
        report_items = without_recruitment_notices(state.report_items(report_date))
        if not report_items:
            first_seen_urls = state.first_seen_on(report_date)
            report_items = [item for item in current_items if item.key in first_seen_urls]

        if _should_skip_duplicate_delivery(new_items, pdf_path, dry_run):
            if report_items:
                state.add_report_items(report_date, report_items)
            state.mark_preparation_skipped(report_date)
            logging.info(
                "No new items and today's report already exists; preserving it and skipping duplicate delivery"
            )
            return None

        report_items = merge_report_items(report_items, new_items)
        summary = summarize(report_items, settings.ollama_url, settings.ollama_model)
        create_pdf(pdf_path, report_date, summary, report_items)
        logging.info("Created PDF: %s", pdf_path)

        if dry_run:
            logging.info("Dry run completed; summary is available in the PDF")
            return None

        state.add_report_items(report_date, report_items)
        prepared = PreparedReport(
            report_date=report_date,
            summary=summary,
            current_items=current_items,
            report_items=report_items,
        )
        state.save_prepared_report(prepared)
        logging.info("Prepared report is ready for scheduled delivery")
        return prepared
    except Exception as error:
        if not dry_run:
            state.mark_preparation_failed(report_date, str(error))
        logging.exception("Report preparation failed")
        raise


def _deliver_prepared_report(
    settings: Settings,
    state: ItemState,
    report_date: str,
    prepared: PreparedReport,
) -> None:
    pdf_path = settings.reports_path / f"{report_date}.pdf"
    if not pdf_path.exists():
        create_pdf(pdf_path, report_date, prepared.summary, prepared.report_items)

    settings.validate_delivery()
    pdf_url = publish_pdf(
        pdf_path,
        report_date,
        settings.github_token,
        settings.github_repository,
        settings.github_branch,
        settings.github_reports_path,
    )
    raw_url = pdf_raw_url(
        settings.github_repository,
        settings.github_branch,
        settings.github_reports_path,
        report_date,
    )
    broadcast_report(
        prepared.summary,
        pdf_url,
        raw_url,
        settings.line_channel_access_token,
    )
    state.add(prepared.current_items, datetime.now(ZoneInfo("Asia/Taipei")).isoformat())
    state.add_report_items(report_date, prepared.report_items)
    state.mark_preparation_sent(report_date)
    logging.info("Published report and sent LINE broadcast: %s", pdf_url)


def _resend_today(
    settings: Settings, state: ItemState, report_date: str
) -> None:
    preparation = state.preparation(report_date)
    if preparation is None:
        raise RuntimeError(
            f"No cached report is available for {report_date}; prepare the report first."
        )

    status, error, prepared = preparation
    if status == "ready" and prepared is not None:
        _deliver_prepared_report(settings, state, report_date, prepared)
        return
    if status == "sent" and prepared is not None:
        settings.validate_line_delivery()
        broadcast_report(
            prepared.summary,
            pdf_preview_url(
                settings.github_repository,
                settings.github_branch,
                settings.github_reports_path,
                report_date,
            ),
            pdf_raw_url(
                settings.github_repository,
                settings.github_branch,
                settings.github_reports_path,
                report_date,
            ),
            settings.line_channel_access_token,
        )
        logging.info("Re-sent today's cached summary to LINE without rebuilding the report")
        return
    if status == "failed":
        raise RuntimeError(f"Today's report preparation failed: {error}")
    raise RuntimeError(
        f"Today's cached report is not ready to send (status: {status})."
    )


def _send_prepared_report(
    settings: Settings, state: ItemState, report_date: str
) -> None:
    waiting_logged = False
    while True:
        preparation = state.preparation(report_date)
        if preparation is None:
            raise RuntimeError(
                f"No report preparation was started for {report_date}; check the 7:00 AM task."
            )

        status, error, prepared = preparation
        if status == "preparing":
            if not waiting_logged:
                logging.info("Report is still being prepared; waiting for completion")
                waiting_logged = True
            time.sleep(15)
            continue
        if status == "failed":
            raise RuntimeError(f"Report preparation failed: {error}")
        if status in {"skipped", "sent"}:
            logging.info("Prepared report status is %s; no delivery needed", status)
            return
        if status != "ready" or prepared is None:
            raise RuntimeError(f"Unexpected prepared report status: {status}")

        _deliver_prepared_report(settings, state, report_date, prepared)
        return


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
    parser = argparse.ArgumentParser(description="Build and deliver the Taiwan energy daily briefing.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="Build a local PDF without delivery.")
    modes.add_argument("--prepare", action="store_true", help="Prepare and save today's report.")
    modes.add_argument(
        "--send-prepared",
        action="store_true",
        help="Wait for today's prepared report, then upload and send it.",
    )
    modes.add_argument(
        "--resend-today",
        action="store_true",
        help="Send today's cached summary and PDF links without rerunning Ollama.",
    )
    modes.add_argument(
        "--test-line-user",
        metavar="USER_ID",
        help="Send a short test message to exactly one LINE user ID.",
    )
    args = parser.parse_args()

    if args.test_line_user is not None:
        settings.validate_line_delivery()
        push_message(
            args.test_line_user,
            LINE_TEST_MESSAGE,
            settings.line_channel_access_token,
        )
        logging.info("Sent a LINE test message to one user")
        return

    report_date = datetime.now(ZoneInfo("Asia/Taipei")).date().isoformat()
    state = ItemState(settings.database_path)
    try:
        if args.resend_today:
            _resend_today(settings, state, report_date)
            return

        if args.send_prepared:
            _send_prepared_report(settings, state, report_date)
            return

        if not args.dry_run and not args.prepare:
            preparation = state.preparation(report_date)
            if preparation is not None and preparation[0] in {"ready", "sent"}:
                _resend_today(settings, state, report_date)
                return

        prepared = _prepare_report(
            settings,
            state,
            report_date,
            dry_run=args.dry_run,
        )
        if prepared is not None and not args.prepare:
            _deliver_prepared_report(settings, state, report_date, prepared)
    finally:
        state.close()


if __name__ == "__main__":
    main()
