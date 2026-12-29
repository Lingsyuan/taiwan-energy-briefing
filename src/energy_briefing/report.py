from datetime import datetime
from html import escape
from pathlib import Path
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from energy_briefing.models import SourceItem


def create_pdf(
    destination: Path,
    report_date: str,
    summary: str,
    items: list[SourceItem],
) -> None:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font_candidates = (
        Path("C:/Windows/Fonts/msjh.ttc"),
        Path("C:/Windows/Fonts/msjh.ttf"),
    )
    font_path = next((path for path in font_candidates if path.exists()), None)
    if font_path is None:
        raise RuntimeError("Traditional Chinese font not found; install Microsoft JhengHei.")
    if "TaiwanCJK" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("TaiwanCJK", str(font_path), subfontIndex=0))

    palette = {
        "background": colors.HexColor("#101722"),
        "card": colors.HexColor("#192534"),
        "card_alt": colors.HexColor("#202F40"),
        "border": colors.HexColor("#304256"),
        "text": colors.HexColor("#F2F6FC"),
        "muted": colors.HexColor("#A7B6C7"),
        "accent": colors.HexColor("#55D6B0"),
        "blue": colors.HexColor("#76B8FF"),
        "gold": colors.HexColor("#F2C66D"),
        "track": colors.HexColor("#2D3C4D"),
    }

    destination.parent.mkdir(parents=True, exist_ok=True)
    page_width, page_height = A4
    margin = 42
    content_width = page_width - margin * 2
    styles = getSampleStyleSheet()
    kicker_style = ParagraphStyle(
        "ReportKicker",
        parent=styles["Normal"],
        fontName="TaiwanCJK",
        fontSize=8,
        leading=12,
        textColor=palette["accent"],
        spaceAfter=5,
    )
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName="TaiwanCJK",
        fontSize=23,
        leading=31,
        textColor=palette["text"],
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName="TaiwanCJK",
        fontSize=9,
        leading=14,
        textColor=palette["muted"],
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="TaiwanCJK",
        fontSize=13,
        leading=19,
        textColor=palette["text"],
        spaceAfter=0,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["BodyText"],
        fontName="TaiwanCJK",
        fontSize=9,
        leading=15,
        textColor=palette["text"],
        spaceAfter=4,
    )
    summary_heading_style = ParagraphStyle(
        "SummaryHeading",
        parent=body_style,
        fontSize=10,
        leading=16,
        textColor=palette["accent"],
        spaceBefore=3,
        spaceAfter=2,
    )
    meta_style = ParagraphStyle(
        "ReportMeta",
        parent=body_style,
        fontSize=7.5,
        leading=11,
        textColor=palette["muted"],
        spaceAfter=0,
    )
    card_title_style = ParagraphStyle(
        "CardTitle",
        parent=body_style,
        fontSize=10,
        leading=15,
        spaceAfter=4,
    )
    number_style = ParagraphStyle(
        "KpiNumber",
        parent=body_style,
        fontSize=25,
        leading=28,
        textColor=palette["accent"],
        alignment=TA_LEFT,
        spaceAfter=0,
    )

    class TopicChart(Flowable):
        def __init__(self, values: list[tuple[str, int, colors.Color]]) -> None:
            super().__init__()
            self.values = values

        def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
            self.width = avail_width
            self.height = max(1, len(self.values)) * 23
            return self.width, self.height

        def draw(self) -> None:
            canvas = self.canv
            max_count = max((count for _, count, _ in self.values), default=0) or 1
            label_width = 88
            count_width = 22
            bar_x = label_width + 8
            bar_width = max(10, self.width - bar_x - count_width - 8)
            for index, (label, count, color) in enumerate(self.values):
                y = self.height - (index + 1) * 23 + 6
                canvas.setFont("TaiwanCJK", 8)
                canvas.setFillColor(palette["muted"])
                canvas.drawString(0, y + 2, label)
                canvas.setFillColor(palette["track"])
                canvas.roundRect(bar_x, y, bar_width, 9, 4.5, fill=1, stroke=0)
                if count:
                    filled_width = max(5, bar_width * count / max_count)
                    canvas.setFillColor(color)
                    canvas.roundRect(bar_x, y, filled_width, 9, 4.5, fill=1, stroke=0)
                canvas.setFillColor(palette["text"])
                canvas.drawRightString(self.width, y + 1, str(count))

    def draw_page(canvas: object, document: SimpleDocTemplate) -> None:
        canvas.saveState()
        canvas.setFillColor(palette["background"])
        canvas.rect(0, 0, page_width, page_height, fill=1, stroke=0)
        canvas.setFillColor(palette["accent"])
        canvas.rect(0, page_height - 5, page_width, 5, fill=1, stroke=0)
        canvas.setStrokeColor(palette["border"])
        canvas.setLineWidth(0.6)
        canvas.line(margin, 31, page_width - margin, 31)
        canvas.setFont("TaiwanCJK", 7.5)
        canvas.setFillColor(palette["muted"])
        canvas.drawString(margin, 18, "台灣能源簡報  |  資訊整理，法規以主管機關原文為準")
        canvas.drawRightString(page_width - margin, 18, f"{document.page:02d}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(destination),
        pagesize=A4,
        rightMargin=margin,
        leftMargin=margin,
        topMargin=34,
        bottomMargin=45,
        title=f"Taiwan Energy Briefing {report_date}",
        author="Taiwan Energy Briefing Agent",
    )
    generated_at = datetime.now(ZoneInfo("Asia/Taipei")).strftime("%Y-%m-%d %H:%M")
    source_count = len({item.source for item in items})

    story = [
        Paragraph("TAIWAN ENERGY  /  DAILY BRIEF", kicker_style),
        Paragraph("台灣能源觀察", title_style),
        Paragraph(
            f"{escape(report_date)}  台灣時間　|　官方資訊與可信新聞　|　涵蓋最近 7 日",
            subtitle_style,
        ),
        Spacer(1, 13),
    ]

    overview = Table(
        [[
            [
                Paragraph("本期概覽", kicker_style),
                Paragraph("政策動態與能源新聞，先看重點再追原文。", subtitle_style),
                Paragraph(f"產生時間：{generated_at}", meta_style),
            ],
            [
                Paragraph(str(len(items)), number_style),
                Paragraph(f"筆追蹤項目　|　{source_count} 個來源", meta_style),
            ],
        ]],
        colWidths=[content_width - 142, 142],
    )
    overview.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), palette["card"]),
                ("BOX", (0, 0), (-1, -1), 0.6, palette["border"]),
                ("LINEBEFORE", (1, 0), (1, 0), 0.6, palette["border"]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 13),
                ("RIGHTPADDING", (0, 0), (-1, -1), 13),
                ("TOPPADDING", (0, 0), (-1, -1), 11),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
            ]
        )
    )
    story.extend([overview, Spacer(1, 17)])

    story.append(Paragraph("01　今日重點", section_style))
    summary_content = []
    for raw_line in summary.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if re.match(r"^[一二三四五六七八九十]+、", line):
            summary_content.append(Paragraph(escape(line), summary_heading_style))
        else:
            summary_content.append(Paragraph(escape(line), body_style))
    if not summary_content:
        summary_content.append(Paragraph("本期沒有可供摘要的內容。", body_style))
    summary_card = Table([[summary_content]], colWidths=[content_width])
    summary_card.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), palette["card"]),
                ("BOX", (0, 0), (-1, -1), 0.6, palette["border"]),
                ("LINEBEFORE", (0, 0), (0, 0), 3, palette["accent"]),
                ("LEFTPADDING", (0, 0), (-1, -1), 13),
                ("RIGHTPADDING", (0, 0), (-1, -1), 13),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.extend([Spacer(1, 7), summary_card, Spacer(1, 16)])

    topics = (
        ("再生能源", ("再生能源", "太陽光電", "風力", "綠電", "光電")),
        ("電力與儲能", ("電力", "電網", "儲能", "電價", "電業")),
        ("淨零與減碳", ("淨零", "碳費", "減碳", "碳排")),
        ("核能", ("核能", "核電")),
    )
    topic_colors = (palette["accent"], palette["blue"], palette["gold"], palette["muted"])
    topic_values = []
    for (label, terms), color in zip(topics, topic_colors):
        count = sum(
            any(term in f"{item.title} {item.description}" for term in terms)
            for item in items
        )
        topic_values.append((label, count, color))

    chart_content = [
        Paragraph("02　議題一覽", section_style),
        Paragraph("依本期來源標題與摘要計數；單一項目可能涉及多個議題。", meta_style),
        Spacer(1, 8),
        TopicChart(topic_values),
    ]
    chart_card = Table([[chart_content]], colWidths=[content_width])
    chart_card.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), palette["card"]),
                ("BOX", (0, 0), (-1, -1), 0.6, palette["border"]),
                ("LEFTPADDING", (0, 0), (-1, -1), 13),
                ("RIGHTPADDING", (0, 0), (-1, -1), 13),
                ("TOPPADDING", (0, 0), (-1, -1), 11),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.extend([chart_card, Spacer(1, 16), Paragraph("03　來源與原文", section_style), Spacer(1, 7)])

    if not items:
        story.append(
            Paragraph(
                "最近 7 日內沒有新增符合能源關鍵字的項目。來源可能尚未更新，請查看原始網站。",
                body_style,
            )
        )

    for index, item in enumerate(items, start=1):
        safe_url = item.url if urlsplit(item.url).scheme in {"http", "https"} else ""
        title = escape(item.title)
        if safe_url:
            title = f"<link href='{escape(safe_url, quote=True)}' color='#F2F6FC'>{title}</link>"
        category_color = (
            palette["gold"]
            if item.category in {"政策公告", "地方政策"}
            else palette["blue"]
        )
        details = [
            Paragraph(
                f"<font color='{category_color.hexval()}'><b>{escape(item.category)}</b></font>"
                f"　{title}",
                card_title_style,
            ),
            Paragraph(
                f"{escape(item.source)}　|　{escape(item.published_at or '日期未提供')}",
                meta_style,
            ),
        ]
        if item.description:
            details.extend(
                [
                    Spacer(1, 5),
                    Paragraph(escape(item.description[:360]), body_style),
                ]
            )
        if safe_url:
            details.extend(
                [
                    Spacer(1, 3),
                    Paragraph(
                        f"<link href='{escape(safe_url, quote=True)}' color='#55D6B0'>開啟官方原文  &gt;</link>",
                        meta_style,
                    ),
                ]
            )
        source_card = Table([[details]], colWidths=[content_width])
        source_card.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), palette["card_alt"]),
                    ("BOX", (0, 0), (-1, -1), 0.5, palette["border"]),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                    ("TOPPADDING", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.extend([source_card, Spacer(1, 7)])

    document.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
