from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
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
ENGLISH_ENERGY_TERMS = (
    "energy",
    "renewable",
    "electricity",
    "power",
    "solar",
    "wind",
    "battery",
    "storage",
    "hydrogen",
    "climate",
    "emissions",
    "net zero",
    "fossil",
    "coal",
    "oil",
    "gas",
    "natural gas",
    "grid",
    "nuclear",
    "carbon emissions",
    "carbon pricing",
    "carbon price",
    "carbon market",
    "carbon capture",
    "carbon dioxide",
    "carbon footprint",
    "greenhouse gas",
)
RECRUITMENT_TERMS = (
    "徵才",
    "職務代理人",
    "徵聘",
    "招募",
    "職缺",
    "甄選",
    "徵選",
    "徵人",
)
RECRUITMENT_PATTERNS = (
    re.compile(r"\bjob\s+(?:opening|openings|vacancy|vacancies)\b", re.IGNORECASE),
    re.compile(r"\b(?:we(?:'re| are) hiring|now hiring|careers)\b", re.IGNORECASE),
    re.compile(r"\brecruitment\s+(?:notice|announcement)\b", re.IGNORECASE),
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


def is_recruitment_notice(title: str, description: str = "") -> bool:
    text = f"{title} {description}"
    return any(term in text for term in RECRUITMENT_TERMS) or any(
        pattern.search(text) for pattern in RECRUITMENT_PATTERNS
    )


def without_recruitment_notices(items: list[SourceItem]) -> list[SourceItem]:
    return [
        item
        for item in items
        if not is_recruitment_notice(item.title, item.description)
    ]


def _is_energy_related(title: str, description: str = "") -> bool:
    text = f"{title} {description}".casefold()
    if any(term in text for term in ENERGY_TERMS):
        return True
    return any(
        re.search(rf"\b{re.escape(term)}\b", text)
        for term in ENGLISH_ENERGY_TERMS
    )


@dataclass
class _NewsCard:
    url: str = ""
    alt_title: str = ""
    title: list[str] = field(default_factory=list)
    published: list[str] = field(default_factory=list)
    description: list[str] = field(default_factory=list)


def parse_rss(xml_content: bytes, feed_url: str) -> list[SourceItem]:
    root = ElementTree.fromstring(xml_content)
    feed_source = root.findtext("./channel/title") or "新聞 RSS"
    if "公布欄" in feed_source:
        category = "政策公告"
    elif "桃園" in feed_source:
        category = "地方政策"
    elif "Carbon Brief" in feed_source:
        category = "國際新聞"
    else:
        category = "中央新聞"
    items: list[SourceItem] = []
    for entry in root.findall(".//item"):
        title = (entry.findtext("title") or "").strip()
        link = (entry.findtext("link") or "").strip()
        description = _clean_description(entry.findtext("description") or "")
        if (
            not title
            or not link
            or not _is_energy_related(title, description)
            or is_recruitment_notice(title, description)
        ):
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
                description=description,
            )
        )
    return items


class _CuratedNewsPageParser(HTMLParser):
    def __init__(self, page_url: str, page_kind: str) -> None:
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.page_kind = page_kind
        self.items: list[SourceItem] = []
        self._current: dict[str, object] | None = None
        self._card_tag = ""
        self._card_depth = 0
        self._stack: list[tuple[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        classes = (values.get("class") or "").split()
        is_card = (
            self.page_kind == "environment"
            and tag == "article"
            and any("article-list-card__CardContainer" in value for value in classes)
        ) or (
            self.page_kind == "iea"
            and tag == "a"
            and "m-news-detailed-listing__link" in classes
        )
        if self._current is None and is_card:
            self._current = _NewsCard()
            self._card_tag = tag
            self._card_depth = len(self._stack)

        capture: str | None = None
        if self._current is not None:
            href = values.get("href") or ""
            if tag == "a" and href:
                self._current.url = urljoin(self.page_url, href)
            alt = values.get("alt") or ""
            if tag == "img" and alt and not self._current.alt_title:
                self._current.alt_title = alt

            if self.page_kind == "environment":
                if tag == "time":
                    capture = "published"
                elif "title" in classes:
                    capture = "title"
                elif "summary" in classes:
                    capture = "description"
            elif self.page_kind == "iea":
                if "m-news-detailed-listing__date" in classes:
                    capture = "published"
                elif "m-news-detailed-listing__title" in classes:
                    capture = "title"

        self._stack.append((tag, capture))

    def handle_data(self, data: str) -> None:
        if self._current is None:
            return
        capture = next((field for _, field in reversed(self._stack) if field), None)
        if capture == "title":
            self._current.title.append(data)
        elif capture == "published":
            self._current.published.append(data)
        elif capture == "description":
            self._current.description.append(data)

    def handle_endtag(self, tag: str) -> None:
        if (
            self._current is not None
            and tag == self._card_tag
            and len(self._stack) == self._card_depth + 1
        ):
            self._finish_card()

        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                break

    def _finish_card(self) -> None:
        current = self._current
        self._current = None
        self._card_tag = ""
        if current is None:
            return

        title = " ".join(" ".join(current.title).split()) or current.alt_title
        description = " ".join(" ".join(current.description).split())
        published = _parse_page_date(" ".join(current.published))
        if not title or not current.url or not published:
            return
        if not _is_energy_related(title, description) or is_recruitment_notice(
            title, description
        ):
            return

        if self.page_kind == "environment":
            source = "環境資訊中心"
            category = "環境新聞"
        else:
            source = "IEA"
            category = "國際能源"
        self.items.append(
            SourceItem(
                title=title,
                url=current.url,
                source=source,
                category=category,
                published_at=published,
                description=description[:1200],
            )
        )


def _parse_page_date(value: str) -> str:
    value = " ".join(value.split())
    chinese_date = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", value)
    if chinese_date:
        year, month, day = map(int, chinese_date.groups())
        return f"{year:04d}-{month:02d}-{day:02d}"
    try:
        return datetime.strptime(value, "%d %B %Y").date().isoformat()
    except ValueError:
        return ""


def parse_news_page(html_content: bytes, page_url: str) -> list[SourceItem]:
    host = (urlsplit(page_url).hostname or "").casefold()
    if host.endswith("e-info.org.tw"):
        page_kind = "environment"
    elif host.endswith("iea.org"):
        page_kind = "iea"
    else:
        raise ValueError(f"Unsupported curated news page: {page_url}")

    parser = _CuratedNewsPageParser(page_url, page_kind)
    parser.feed(html_content.decode("utf-8", errors="replace"))
    return parser.items


def collect_rss_feed(feed_url: str) -> list[SourceItem]:
    return parse_rss(_read_url(feed_url), feed_url)


def collect_news_page(page_url: str) -> list[SourceItem]:
    return parse_news_page(_read_url(page_url), page_url)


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