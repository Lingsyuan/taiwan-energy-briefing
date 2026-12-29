import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from energy_briefing.__main__ import _should_skip_duplicate_delivery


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
        self.assertFalse(
            _should_skip_duplicate_delivery(
                [object()], Path("missing-report.pdf"), False
            )
        )


if __name__ == "__main__":
    unittest.main()
