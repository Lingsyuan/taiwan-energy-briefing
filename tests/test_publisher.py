import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from energy_briefing.publisher import pdf_raw_url, publish_pdf


class PublisherTests(unittest.TestCase):
    def test_returns_github_pdf_preview_url(self) -> None:
        with TemporaryDirectory() as directory:
            pdf_path = Path(directory) / "briefing.pdf"
            pdf_path.write_bytes(b"%PDF-test")
            responses = [
                {"private": False},
                {"sha": "existing-file-sha"},
                {"content": {"download_url": "https://raw.example/report.pdf"}},
            ]

            with patch(
                "energy_briefing.publisher._github_request", side_effect=responses
            ):
                url = publish_pdf(
                    pdf_path=pdf_path,
                    report_date="2026-12-29",
                    token="test-token",
                    repository="owner/repository",
                    branch="main",
                    reports_path="reports",
                )

        self.assertEqual(
            url,
            "https://github.com/owner/repository/blob/main/reports/2026-12-29.pdf",
        )

    def test_builds_github_raw_download_url(self) -> None:
        self.assertEqual(
            pdf_raw_url("owner/repository", "main", "reports", "2026-12-29"),
            "https://raw.githubusercontent.com/owner/repository/main/"
            "reports/2026-12-29.pdf",
        )


if __name__ == "__main__":
    unittest.main()
