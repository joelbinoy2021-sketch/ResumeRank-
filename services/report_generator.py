"""
PDF Report Generator for ResumeRank using ReportLab.

Generates a clean, professional downloadable PDF report containing:
- Resume score (with disclaimer)
- Job match score, if available
- Identified technical and soft skills
- Missing skills & skills gap priority
- Strengths and weaknesses
- AI recommendations
- Date of analysis
"""

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0f172a")
PRIMARY = colors.HexColor("#2563eb")
PURPLE = colors.HexColor("#7c3aed")
MUTED = colors.HexColor("#64748b")
LIGHT_BG = colors.HexColor("#f8fafc")
BORDER = colors.HexColor("#e2e8f0")
SUCCESS = colors.HexColor("#059669")
DANGER = colors.HexColor("#dc2626")


def _safe(text: str) -> str:
    """Escape XML special characters for ReportLab Paragraph markup."""
    return escape(str(text or ""))


def generate_analysis_pdf(analysis, resume, job_description=None) -> io.BytesIO:
    """Build and return an in-memory PDF report BytesIO buffer."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"ResumeRank Report - {resume.original_filename}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RRTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=NAVY,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "RRSubtitle",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=MUTED,
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "RRSection",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=PRIMARY,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "RRBody",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=NAVY,
        leading=13.5,
        spaceAfter=4,
    )
    note_style = ParagraphStyle(
        "RRNote",
        parent=styles["Normal"],
        fontSize=8,
        textColor=MUTED,
        leading=11,
        spaceBefore=6,
    )

    data = analysis.result
    story = []

    # Header
    story.append(Paragraph("ResumeRank — Resume Analysis Report", title_style))
    date_str = analysis.created_at.strftime("%B %d, %Y at %H:%M UTC")
    story.append(
        Paragraph(
            f"Resume: <b>{_safe(resume.original_filename)}</b> &nbsp;|&nbsp; "
            f"Analyzed: {_safe(date_str)} &nbsp;|&nbsp; "
            f"Engine: {_safe(analysis.analysis_source)}",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER, spaceAfter=12))

    # Score Summary Cards
    jm = data.get("job_match")
    score_cells = [
        [
            Paragraph("<b>ESTIMATED RESUME SCORE</b>", subtitle_style),
            Paragraph(
                "<b>JOB MATCH ESTIMATE</b>" if jm else "<b>ANALYSIS STATUS</b>",
                subtitle_style,
            ),
        ],
        [
            Paragraph(
                f"<font size='22' color='#2563eb'><b>{analysis.overall_score}</b></font>"
                f"<font size='12' color='#64748b'> / 100 ({_safe(analysis.score_label)})</font>",
                body_style,
            ),
            Paragraph(
                f"<font size='22' color='#7c3aed'><b>{jm['match_percentage']}%</b></font>"
                if jm
                else "<font size='12' color='#059669'><b>General Review</b></font>",
                body_style,
            ),
        ],
    ]
    score_table = Table(score_cells, colWidths=[3.45 * inch, 3.45 * inch])
    score_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
            ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ])
    )
    story.append(score_table)
    story.append(
        Paragraph(
            _safe(data.get("score_disclaimer", "")),
            note_style,
        )
    )

    # Skills Identified
    story.append(Paragraph("Identified Skills", section_style))
    tech = data.get("technical_skills", [])
    soft = data.get("soft_skills", [])
    story.append(
        Paragraph(
            f"<b>Technical Skills ({len(tech)}):</b> "
            f"{_safe(', '.join(tech) if tech else 'None clearly detected')}",
            body_style,
        )
    )
    story.append(
        Paragraph(
            f"<b>Soft Skills ({len(soft)}):</b> "
            f"{_safe(', '.join(soft) if soft else 'None clearly detected')}",
            body_style,
        )
    )

    # Job Match & Missing Skills
    if jm:
        story.append(Paragraph("Job Description Match & Missing Skills", section_style))
        if job_description and job_description.title:
            story.append(
                Paragraph(f"<b>Target Role:</b> {_safe(job_description.title)}", body_style)
            )
        missing = jm.get("missing_skills", [])
        matching = jm.get("matching_skills", [])
        story.append(
            Paragraph(
                f"<b>Matching Skills:</b> {_safe(', '.join(matching) if matching else 'None')}",
                body_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Missing Skills:</b> {_safe(', '.join(missing) if missing else 'None identified')}",
                body_style,
            )
        )
        if jm.get("relevant_experience"):
            story.append(Paragraph(_safe(jm["relevant_experience"]), body_style))
        story.append(Paragraph(_safe(jm.get("disclaimer", "")), note_style))

    # Strengths & Weaknesses
    story.append(Paragraph("Strengths", section_style))
    for item in data.get("strengths", []):
        story.append(Paragraph(f"<font color='#059669'>•</font> {_safe(item)}", body_style))

    story.append(Paragraph("Weaknesses & Areas to Improve", section_style))
    for item in data.get("weaknesses", []):
        story.append(Paragraph(f"<font color='#dc2626'>•</font> {_safe(item)}", body_style))

    # Recommendations
    story.append(Paragraph("AI Actionable Recommendations", section_style))
    for idx, item in enumerate(data.get("actionable_suggestions", []), start=1):
        story.append(Paragraph(f"<b>{idx}.</b> {_safe(item)}", body_style))

    # Ethics footer
    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.75, color=BORDER, spaceAfter=6))
    story.append(
        Paragraph(
            _safe(data.get("ethics_note", ""))
            + " &nbsp;Generated by ResumeRank.",
            note_style,
        )
    )

    doc.build(story)
    buffer.seek(0)
    return buffer
