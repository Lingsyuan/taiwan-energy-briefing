import unittest
import json
from unittest.mock import patch

from energy_briefing.line import format_report_message, push_message, reply_report


class LineMessageTests(unittest.TestCase):
    def test_push_message_targets_only_the_requested_user(self) -> None:
        with patch("energy_briefing.line.urlopen") as urlopen:
            push_message("U-test-user", "單一好友測試", "channel-token")

        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.line.me/v2/bot/message/push")
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(body["to"], "U-test-user")
        self.assertEqual(body["messages"][0]["text"], "單一好友測試")

    def test_message_keeps_the_complete_summary_and_preview_link(self) -> None:
        summary = "二、本期法規與政策\n" + ("完整摘要內容。" * 500)
        preview_url = (
            "https://github.com/owner/repository/blob/main/reports/2026-12-29.pdf"
        )
        raw_url = (
            "https://raw.githubusercontent.com/owner/repository/main/"
            "reports/2026-12-29.pdf"
        )

        message = format_report_message(summary, preview_url, raw_url)

        self.assertIn(summary, message)
        self.assertIn(preview_url, message)
        self.assertIn(raw_url, message)
        self.assertIn("請在外部瀏覽器開啟", message)

    def test_message_rejects_text_beyond_line_limit_instead_of_truncating(self) -> None:
        with self.assertRaises(RuntimeError):
            format_report_message(
                "摘要" * 3000,
                "https://example.tw/preview.pdf",
                "https://example.tw/report.pdf",
            )

    def test_reply_uses_the_same_complete_message_as_broadcast(self) -> None:
        summary = "完整摘要"
        preview_url = (
            "https://github.com/owner/repository/blob/main/reports/2026-12-29.pdf"
        )
        raw_url = (
            "https://raw.githubusercontent.com/owner/repository/main/"
            "reports/2026-12-29.pdf"
        )

        with patch("energy_briefing.line.urlopen") as urlopen:
            reply_report(
                "reply-token", summary, preview_url, raw_url, "channel-token"
            )

        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url, "https://api.line.me/v2/bot/message/reply"
        )
        self.assertEqual(
            request.headers["Authorization"], "Bearer channel-token"
        )
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(body["replyToken"], "reply-token")
        self.assertEqual(
            body["messages"][0]["text"],
            format_report_message(summary, preview_url, raw_url),
        )


if __name__ == "__main__":
    unittest.main()
