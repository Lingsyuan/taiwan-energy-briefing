import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from energy_briefing.__main__ import _resend_today, _should_skip_duplicate_delivery
from energy_briefing.config import Settings
from energy_briefing.models import SourceItem
from energy_briefing.state import ItemState, PreparedReport, merge_report_items


class WorkflowTests(unittest.TestCase):
    def test_resending_sent_report_uses_cached_summary_and_does_not_summarize(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            settings = Settings(
                root=root,
                news_feeds=(),
                ollama_url="http://127.0.0.1:11434",
                ollama_model="qwen2.5:7b",
                line_channel_access_token="line-token",
                line_channel_secret="",
                github_token="",
                github_repository="owner/repository",
                github_branch="main",
                github_reports_path="reports",
                webhook_host="127.0.0.1",
                webhook_port=8443,
                webhook_tls_cert_path=None,
                webhook_tls_key_path=None,
                database_path=root / "state.sqlite3",
                reports_path=root / "reports",
            )
            item = SourceItem(
                title="能源署公告",
                url="https://example.tw/notice",
                source="能源署",
                category="政策公告",
            )
            report = PreparedReport(
                report_date="2026-12-29",
                summary="已快取的完整摘要",
                current_items=[item],
                report_items=[item],
            )
            state = ItemState(settings.database_path)
            state.begin_preparation(report.report_date)
            state.save_prepared_report(report)
            state.mark_preparation_sent(report.report_date)
            try:
                with patch("energy_briefing.__main__.broadcast_report") as send_report:
                    with patch("energy_briefing.__main__.summarize") as summarize:
                        _resend_today(settings, state, report.report_date)

                send_report.assert_called_once_with(
                    "已快取的完整摘要",
                    "https://github.com/owner/repository/blob/main/"
                    "reports/2026-12-29.pdf",
                    "https://raw.githubusercontent.com/owner/repository/main/"
                    "reports/2026-12-29.pdf",
                    "line-token",
                )
                summarize.assert_not_called()
            finally:
                state.close()

    def test_existing_same_day_report_skips_empty_duplicate_delivery(self) -> None:
        with TemporaryDirectory() as directory:
            report = Path(directory) / "2026-12-29.pdf"
            report.write_bytes(b"existing full report")

            self.assertTrue(_should_skip_duplicate_delivery([], report, False))

    def test_dry_run_can_recreate_report_without_new_items(self) -> None:
        with TemporaryDirectory() as directory:
            report = Path(directory) / "2026-12-29.pdf"
            report.write_bytes(b"existing full report")

            self.assertFalse(_should_skip_duplicate_delivery([], report, True))

    def test_new_items_are_not_skipped(self) -> None:
        item = SourceItem(
            title="新公告",
            url="https://example.tw/new",
            source="能源署",
            category="政策公告",
        )
        self.assertFalse(
            _should_skip_duplicate_delivery(
                [item], Path("missing-report.pdf"), False
            )
        )

    def test_daily_archive_merges_new_items_without_dropping_existing_content(self) -> None:
        first = SourceItem(
            title="第一則能源公告",
            url="https://example.tw/first",
            source="能源署",
            category="政策公告",
        )
        second = SourceItem(
            title="第二則能源公告",
            url="https://example.tw/second",
            source="能源署",
            category="政策公告",
        )

        merged = merge_report_items([first], [second, first])

        self.assertEqual(merged, [first, second])

    def test_daily_archive_persists_all_source_fields(self) -> None:
        item = SourceItem(
            title="屋頂光電公告",
            url="https://example.tw/solar",
            source="能源署",
            category="政策公告",
            published_at="2026-12-29",
            description="公告全文摘要",
        )
        with TemporaryDirectory() as directory:
            state = ItemState(Path(directory) / "state.sqlite3")
            state.add_report_items("2026-12-29", [item])

            self.assertEqual(state.report_items("2026-12-29"), [item])
            state.close()

    def test_prepared_report_round_trips_for_the_delivery_task(self) -> None:
        item = SourceItem(
            title="能源署公告",
            url="https://example.tw/notice",
            source="能源署",
            category="政策公告",
            published_at="2026-12-29",
            description="公告摘要",
        )
        report = PreparedReport(
            report_date="2026-12-29",
            summary="完整 LINE 摘要",
            current_items=[item],
            report_items=[item],
        )
        with TemporaryDirectory() as directory:
            state = ItemState(Path(directory) / "state.sqlite3")
            state.begin_preparation(report.report_date)
            state.save_prepared_report(report)

            status, error, loaded = state.preparation(report.report_date)

            self.assertEqual(status, "ready")
            self.assertEqual(error, "")
            self.assertEqual(loaded, report)
            state.mark_preparation_sent(report.report_date)
            self.assertEqual(state.preparation(report.report_date)[0], "sent")
            state.close()

    def test_latest_prepared_report_returns_latest_ready_or_sent_report(self) -> None:
        item = SourceItem(
            title="能源署公告",
            url="https://example.tw/notice",
            source="能源署",
            category="政策公告",
        )
        old_report = PreparedReport(
            report_date="2026-12-28",
            summary="昨天摘要",
            current_items=[item],
            report_items=[item],
        )
        latest_report = PreparedReport(
            report_date="2026-12-29",
            summary="今天摘要",
            current_items=[item],
            report_items=[item],
        )
        with TemporaryDirectory() as directory:
            state = ItemState(Path(directory) / "state.sqlite3")
            state.begin_preparation(old_report.report_date)
            state.save_prepared_report(old_report)
            state.mark_preparation_sent(old_report.report_date)
            state.begin_preparation(latest_report.report_date)
            state.save_prepared_report(latest_report)

            self.assertEqual(state.latest_prepared_report(), old_report)
            state.mark_preparation_sent(latest_report.report_date)
            self.assertEqual(state.latest_prepared_report(), latest_report)
            state.close()


if __name__ == "__main__":
    unittest.main()
