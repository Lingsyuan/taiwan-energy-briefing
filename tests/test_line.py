import unittest

from energy_briefing.line import format_report_message


class LineMessageTests(unittest.TestCase):
    def test_message_keeps_the_complete_summary_and_preview_link(self) -> None:
        summary = "二、本期法規與政策\n" + ("完整摘要內容。" * 500)
        url = "https://github.com/owner/repository/blob/main/reports/2026-12-29.pdf"

        message = format_report_message(summary, url)

        self.assertIn(summary, message)
        self.assertTrue(message.endswith(url))

    def test_message_rejects_text_beyond_line_limit_instead_of_truncating(self) -> None:
        with self.assertRaises(RuntimeError):
            format_report_message("摘要" * 3000, "https://example.tw/report.pdf")


if __name__ == "__main__":
    unittest.main()
