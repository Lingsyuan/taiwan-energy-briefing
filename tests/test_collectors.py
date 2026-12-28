import unittest
from datetime import datetime, timedelta, timezone

from energy_briefing.collectors import _LawNoticeParser, is_recent, parse_rss
from energy_briefing.models import SourceItem


class CollectorTests(unittest.TestCase):
    def test_law_parser_keeps_energy_notices_and_converts_roc_date(self) -> None:
        parser = _LawNoticeParser()
        parser.feed(
            '<table><tr><td>1.</td><td>115-12-29</td><td>法規草案</td>'
            '<td><a href="/LawContent.aspx?id=1">再生能源發展條例修正草案</a></td></tr>'
            '<tr><td>2.</td><td>115-12-29</td><td>法規命令</td>'
            '<td><a href="/LawContent.aspx?id=2">食品衛生管理辦法</a></td></tr></table>'
        )

        self.assertEqual(len(parser.items), 1)
        self.assertEqual(parser.items[0].title, "再生能源發展條例修正草案")
        self.assertEqual(parser.items[0].published_at, "2026-12-29")
        self.assertEqual(parser.items[0].url, "https://law.moj.gov.tw/LawContent.aspx?id=1")

    def test_rss_parser_extracts_source_and_strips_html(self) -> None:
        xml = '''<rss version="2.0"><channel><title>中央社即時新聞 科技新聞</title><item>
            <title>台灣電網新增儲能設施</title>
            <link>https://news.example.tw/energy</link>
            <description><![CDATA[<p>電網更新 <b>儲能</b></p>]]></description>
            <pubDate>Tue, 29 Dec 2026 01:00:00 GMT</pubDate>
        </item></channel></rss>'''.encode("utf-8")

        items = parse_rss(xml, "https://feed.example.tw/rss")

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].source, "中央社即時新聞 科技新聞")
        self.assertEqual(items[0].description, "電網更新 儲能")

    def test_energy_administration_bulletin_is_a_policy_notice(self) -> None:
        xml = '''<rss version="2.0"><channel>
            <title>經濟部能源署 - 公布欄 - RSS</title>
            <item>
                <title>再生能源發電設備公告</title>
                <link>https://energy.example.tw/notice</link>
                <description><![CDATA[設備相關公告內容]]></description>
                <pubDate>Tue, 29 Dec 2026 01:00:00 GMT</pubDate>
            </item>
        </channel></rss>'''.encode("utf-8")

        items = parse_rss(xml, "https://energy.example.tw/feed")

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].category, "政策公告")

    def test_recent_window_includes_weekly_official_updates(self) -> None:
        now = datetime.now(timezone.utc)
        recent = SourceItem(
            title="能源新聞",
            url="https://example.tw/recent",
            source="官方 RSS",
            category="中央新聞",
            published_at=(now - timedelta(days=6)).isoformat(),
        )
        stale = SourceItem(
            title="能源新聞",
            url="https://example.tw/stale",
            source="官方 RSS",
            category="中央新聞",
            published_at=(now - timedelta(days=8)).isoformat(),
        )

        self.assertTrue(is_recent(recent))
        self.assertFalse(is_recent(stale))


if __name__ == "__main__":
    unittest.main()