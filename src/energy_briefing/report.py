from datetime import datetime
from html import escape
from pathlib import Path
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
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    font_candidates = (
        Path("C:/Windows/Fonts/msjh.ttc"),
        Path("C:/Windows/Fonts/msjh.ttf"),
    )
    font_path = next((path for path in font_candidates if path.exists()), None)
    if font_path is None:
        raise RuntimeError("Traditional Chinese font not found; install Microsoft JhengHei.")
    pdfmetrics.registerFont(TTFont("TaiwanCJK", str(font_path), subfontIndex=0))

    destination.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Title"], fontName="TaiwanCJK", fontSize=20,
        leading=28, textColor=colors.HexColor("#173B3F"), alignment=TA_LEFT,
    )
    heading_style = ParagraphStyle(
        "SectionHeading", parent=styles["Heading2"], fontName="TaiwanCJK",
        fontSize=13, leading=20, textColor=colors.HexColor("#173B3F"),
    )
    body_style = ParagraphStyle(
        "ReportBody", parent=styles["BodyText"], fontName="TaiwanCJK",
        fontSize=10, leading=17, spaceAfter=5,
    )
    meta_style = ParagraphStyle(
        "ReportMeta", parent=body_style, fontSize=8, leading=13,
        textColor=colors.HexColor("#58696A"),
    )

    story = [
        Paragraph("台灣能源法規與新聞日報", title_style),
        Paragraph(f"報告日期：{escape(report_date)}（台灣時間）", meta_style),
        Paragraph(
            f"產生時間：{datetime.now(ZoneInfo('Asia/Taipei')).strftime('%Y-%m-%d %H:%M %Z')}",
            meta_style,
        ),
        Spacer(1, 14),
        Paragraph("分析摘要", heading_style),
    ]
    for line in summary.splitlines():
        if line.strip():
            story.append(Paragraph(escape(line), body_style))

    story.extend([Spacer(1, 10), Paragraph("來源清單", heading_style)])
    if not items:
        story.append(Paragraph("本次監測未發現符合條件的新增項目。", body_style))
    for index, item in enumerate(items, start=1):
        title = escape(item.title)
        source = escape(item.source)
        url = escape(item.url, quote=True)
        story.append(
            Paragraph(
                f"[{index}] {title}<br/><font color='#58696A'>{source} | "
                f"{escape(item.published_at or '日期未提供')}</font><br/>"
                f"<link href='{url}' color='#176B72'>查看原始來源</link>",
                body_style,
            )
        )

    document = SimpleDocTemplate(
        str(destination), pagesize=A4, rightMargin=48, leftMargin=48,
        topMargin=46, bottomMargin=46, title=f"Taiwan Energy Briefing {report_date}",
        author="Taiwan Energy Briefing Agent",
    )
    document.build(story)