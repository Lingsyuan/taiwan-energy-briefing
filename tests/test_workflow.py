import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from energy_briefing.__main__ import _should_skip_duplicate_delivery
from energy_briefing.models import SourceItem
from energy_briefing.state import ItemState, PreparedReport, merge_report_items


class WorkflowTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
