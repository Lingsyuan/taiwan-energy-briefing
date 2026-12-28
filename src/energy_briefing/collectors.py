from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from energy_briefing.models import SourceItem

MOJ_NEWS_URL = "https://law.moj.gov.tw/News/NewsList.aspx"
ENERGY_TERMS = (
    "能源",
    "電力",
    "電業",
    "再生能源",
    "太陽光電",
    "風力",
    "電網",
    "儲能",
    "核能",
    "淨零",
    "碳費",
    "綠能",
)


def _read_url(url: str, timeout: int = 20) -> bytes:
    request = Request(url, headers={"User-Agent": "TaiwanEnergyBriefing/1.0"})
    with urlopen(request, timeout=timeout) as response:
        return response.read()


class _LawNoticeParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[SourceItem] = []
        self._row_text: list[str] | None = None
        self._row_link = ""
        self._row_title: list[str] = []
        self._in_title_link = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._row_text = []
            self._row_link = ""
            self._row_title = []
        elif tag == "a" and self._row_text is not None and not self._row_link:
            self._row_link = dict(attrs).get("href") or ""
            self._in_title_link = bool(self._row_link)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            self._in_title_link = False
        elif tag == "tr" and self._row_text is not None:
            self._finish_row()

    def handle_data(self, data: str) -> None:
        if self._row_text is not None:
            value = " ".join(data.split())
            if value:
                self._row_text.append(value)
                if self._in_title_link:
                    self._row_title.append(value)

    def _finish_row(self) -> None:
        text = " ".join(self._row_text or [])
        self._row_text = None
        if not text or not any(term in text for term in ENERGY_TERMS):
            return

        date_match = re.search(r"(?<!\d)(\d{2,3})-(\d{1,2})-(\d{1,2})(?!\d)", text)
        published_at = ""
        if date_match:
            year, month, day = map(int, date_match.groups())
            published_at = f"{year + 1911:04d}-{month:02d}-{day:02d}"

        title = " ".join(self._row_title).strip()
        if not title:
            title = re.sub(r"^\d+\.\s*", "", text).strip()
        if title and self._row_link:
            self.items.append(
                SourceItem(
                    title=title,
                    url=urljoin(MOJ_NEWS_URL, self._row_link),
                    source="法務部全國法規資料庫",
                    category="法規動態",
                    published_at=published_at,
                )
            )


def collect_law_notices() -> list[SourceItem]:
    parser = _LawNoticeParser()
    parser.feed(_read_url(MOJ_NEWS_URL).decode("utf-8", errors="replace"))
    return parser.items


def _clean_description(value: str) -> str:
    class TextExtractor(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.parts: list[str] = []

        def handle_data(self, data: str) -> None:
            text = " ".join(data.split())
            if text:
                self.parts.append(text)

    parser = TextExtractor()
    parser.feed(value)
    return " ".join(parser.parts)[:1200]


def parse_rss(xml_content: bytes, feed_url: str) -> list[SourceItem]:
    root = ElementTree.fromstring(xml_content)
    feed_source = root.findtext("./channel/title") or "新聞 RSS"
    category = "政策公告" if "公布欄" in feed_source else "中央新聞"
    items: list[SourceItem] = []
    for entry in root.findall(".//item"):
        title = (entry.findtext("title") or "").strip()
        link = (entry.findtext("link") or "").strip()
        if not title or not link or not any(term in title for term in ENERGY_TERMS):
            continue

        source = entry.findtext("source") or feed_source
        published = entry.findtext("pubDate") or ""
        if published:
            try:
                published = parsedate_to_datetime(published).astimezone(timezone.utc).isoformat()
            except (TypeError, ValueError, OverflowError):
                pass

        items.append(
            SourceItem(
                title=title,
                url=link,
                source=source.strip(),
                category=category,
                published_at=published,
                description=_clean_description(entry.findtext("description") or ""),
            )
        )
    return items


def collect_rss_feed(feed_url: str) -> list[SourceItem]:
    return parse_rss(_read_url(feed_url), feed_url)


def is_recent(item: SourceItem, hours: int = 168) -> bool:
    if not item.published_at:
        return True
    try:
        published = datetime.fromisoformat(item.published_at)
    except ValueError:
        return True
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    return published >= datetime.now(timezone.utc) - timedelta(hours=hours)