"""PDF reports, built with ReportLab."""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from app.labels import humanize
from app.models import Collection
from app.schemas.trials import Comparison

_FONT_DIR = Path(__file__).parent.parent / "assets" / "fonts"
# The PDF standard fonts cover only Latin-1; trial records also use characters such as ≥, µ and ł.
pdfmetrics.registerFont(TTFont("Body", _FONT_DIR / "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Body-Bold", _FONT_DIR / "DejaVuSans-Bold.ttf"))

_INK = colors.HexColor("#12283A")
_MUTED = colors.HexColor("#566673")
_RULE = colors.HexColor("#CBD5DB")
_DIFFERENT = colors.HexColor("#FFF3C9")

_TITLE = ParagraphStyle("title", fontName="Body-Bold", fontSize=16, leading=21, textColor=_INK)
_BODY = ParagraphStyle(
    "body", fontName="Body", fontSize=8, leading=11, textColor=_INK, alignment=TA_LEFT
)
_HEAD = ParagraphStyle("head", parent=_BODY, fontName="Body-Bold")
_SMALL = ParagraphStyle("small", parent=_BODY, fontSize=7, leading=9.5, textColor=_MUTED)

_DISCLAIMER = (
    "Source: ClinicalTrials.gov, U.S. National Library of Medicine. Records can change after this "
    "report was made. For research and education only; not medical advice."
)
_MAX_CELL = 600  # One table row must fit on a page, so very long cells are shortened.


def comparison_report(comparison: Comparison) -> bytes:
    trials = comparison.trials
    rows: list[tuple[str, str | None, list[str]]] = [
        ("Status", "overall_status", [humanize(t.overall_status) for t in trials]),
        ("Phase", "phases", [_join(humanize(p) for p in t.phases) for t in trials]),
        ("Study type", "study_type", [humanize(t.study_type) for t in trials]),
        ("Sponsor", "sponsor_name", [t.sponsor_name or "–" for t in trials]),
        ("Conditions", "conditions", [_join(t.conditions) for t in trials]),
        (
            "Interventions",
            "interventions",
            [_join(i.name for i in t.interventions) for t in trials],
        ),
        (
            "Primary outcomes",
            "primary_outcomes",
            [_join((o.measure for o in t.primary_outcomes), "; ") for t in trials],
        ),
        (
            "Enrollment",
            "enrollment_count",
            [_enrollment(t.enrollment_count, t.enrollment_type) for t in trials],
        ),
        ("Allocation", "allocation", [humanize(t.allocation) for t in trials]),
        ("Masking", "masking", [humanize(t.masking) for t in trials]),
        ("Start", "start_date", [_date(t.start_date) for t in trials]),
        ("Completion", "completion_date", [_date(t.completion_date) for t in trials]),
        (
            "Ages",
            "minimum_age",
            [f"{t.minimum_age or '–'} to {t.maximum_age or '–'}" for t in trials],
        ),
        ("Countries", "countries", [_join(t.countries) for t in trials]),
        ("Results posted", "has_results", ["Yes" if t.has_results else "No" for t in trials]),
    ]
    header = [_cell("", _HEAD)] + [
        Paragraph(f"{t.nct_id}<br/>{_text(t.brief_title, 160)}", _HEAD) for t in trials
    ]
    body = [[_cell(label, _HEAD), *(_cell(v) for v in values)] for label, _, values in rows]
    differing = set(comparison.differing_fields)
    highlights = [
        ("BACKGROUND", (1, i), (-1, i), _DIFFERENT)
        for i, (_, field, _) in enumerate(rows, start=1)
        if field in differing
    ]
    label_width = 32 * mm
    page = landscape(A4)
    column = (page[0] - 30 * mm - label_width) / len(trials)
    return _build(
        "Trial comparison",
        "Shaded rows differ between the trials.",
        [header, *body],
        [label_width, *[column] * len(trials)],
        highlights,
    )


def collection_report(collection: Collection) -> bytes:
    header = [
        _cell(h, _HEAD)
        for h in ("Trial", "Status", "Phase", "Sponsor", "Enrollment", "Start", "Note")
    ]
    rows = [
        [
            Paragraph(f"{i.nct_id}<br/>{_text(i.trial.brief_title, 200)}", _BODY),
            _cell(humanize(i.trial.overall_status)),
            _cell(_join(humanize(p) for p in i.trial.phases)),
            _cell(i.trial.sponsor_name or "–"),
            _cell(_enrollment(i.trial.enrollment_count, i.trial.enrollment_type)),
            _cell(_date(i.trial.start_date)),
            _cell(i.note or "–"),
        ]
        for i in collection.items
    ]
    widths = [w * mm for w in (82, 27, 22, 42, 27, 23, 44)]
    count = f"{len(rows)} saved trial{'' if len(rows) == 1 else 's'}."
    subtitle = f"{collection.description} {count}".strip()
    return _build(collection.name, subtitle, [header, *rows], widths, [])


def _build(
    title: str,
    subtitle: str,
    rows: list[list[Any]],
    widths: Sequence[float],
    extra_styles: list[tuple[Any, ...]],
) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=title,
        author="ClinicalTrials Intelligence Platform",
    )
    table = LongTable(rows, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, _INK),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, _RULE),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                *extra_styles,
            ]
        )
    )
    generated = datetime.now(UTC).strftime("%d %B %Y, %H:%M UTC")
    story = [
        Paragraph(escape(title), _TITLE),
        Spacer(1, 2 * mm),
        Paragraph(escape(subtitle), _BODY),
        Paragraph(f"Generated {generated}", _SMALL),
        Spacer(1, 5 * mm),
        table,
    ]
    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


def _footer(canvas: Any, document: Any) -> None:
    canvas.saveState()
    canvas.setFont("Body", 6.5)
    canvas.setFillColor(_MUTED)
    canvas.drawString(15 * mm, 8 * mm, _DISCLAIMER)
    canvas.drawRightString(document.pagesize[0] - 15 * mm, 8 * mm, f"Page {document.page}")
    canvas.restoreState()


def _text(value: str, limit: int = _MAX_CELL) -> str:
    """Shorten, then escape: ReportLab reads paragraph text as XML markup."""
    return escape(value if len(value) <= limit else value[: limit - 1].rstrip() + "…")


def _cell(value: str, style: ParagraphStyle = _BODY) -> Paragraph:
    return Paragraph(_text(value), style)


def _join(values: Any, separator: str = ", ") -> str:
    return separator.join(values) or "–"


def _date(value: date | None) -> str:
    return value.strftime("%b %Y") if value else "–"


def _enrollment(count: int | None, kind: str | None) -> str:
    if count is None:
        return "–"
    return f"{count:,} ({kind.lower()})" if kind else f"{count:,}"
