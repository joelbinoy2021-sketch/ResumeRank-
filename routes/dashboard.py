"""
Dashboard route for ResumeRank.

Shows key user-scoped metrics:
- Total resumes analyzed
- Average resume score
- Latest analysis
- Total unique skills identified
- Recent analysis history & score progression chart data
"""

from flask import Blueprint, render_template
from flask_login import current_user, login_required

from models import Resume, ResumeAnalysis

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Render the authenticated user's analytics dashboard."""
    analyses = (
        ResumeAnalysis.query.filter_by(user_id=current_user.id)
        .order_by(ResumeAnalysis.created_at.desc())
        .all()
    )
    resumes_count = Resume.query.filter_by(user_id=current_user.id).count()
    total_analyses = len(analyses)

    avg_score = (
        round(sum(a.overall_score for a in analyses) / total_analyses)
        if total_analyses
        else 0
    )
    latest_analysis = analyses[0] if analyses else None

    # Aggregate unique skills discovered across the user's analyses
    unique_skills = set()
    for analysis in analyses:
        data = analysis.result
        for s in data.get("technical_skills", []):
            unique_skills.add(s)
        for s in data.get("soft_skills", []):
            unique_skills.add(s)

    # Chart data (oldest -> newest, up to last 8 analyses)
    chronological = list(reversed(analyses[:8]))
    chart_labels = [a.created_at.strftime("%b %d") for a in chronological]
    chart_scores = [a.overall_score for a in chronological]
    chart_matches = [
        a.job_match_score if a.job_match_score is not None else None
        for a in chronological
    ]

    return render_template(
        "dashboard.html",
        total_analyses=total_analyses,
        resumes_count=resumes_count,
        avg_score=avg_score,
        latest_analysis=latest_analysis,
        skills_count=len(unique_skills),
        recent_analyses=analyses[:6],
        top_skills=sorted(unique_skills)[:12],
        chart_labels=chart_labels,
        chart_scores=chart_scores,
        chart_matches=chart_matches,
    )
