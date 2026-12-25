"""
Analysis, Job Description Matching, History, Compare, and PDF Export routes.

All endpoints verify that the logged-in user owns the requested resource.
"""

import json

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required

from models import JobDescription, Resume, ResumeAnalysis, db
from services.ai_analyzer import analyze_resume
from services.report_generator import generate_analysis_pdf

analysis_bp = Blueprint("analysis", __name__)


def _get_or_404(model, obj_id: int):
    """SQLAlchemy 2.0-compatible primary-key lookup."""
    instance = db.session.get(model, obj_id)
    if not instance:
        abort(404)
    return instance


@analysis_bp.route("/resumes/<int:resume_id>/run", methods=["POST"])
@login_required
def run(resume_id: int):
    """Run AI / local resume analysis with optional job description comparison."""
    resume = _get_or_404(Resume, resume_id)
    if resume.user_id != current_user.id:
        abort(403)

    if resume.is_scanned or not (resume.extracted_text or "").strip():
        flash(
            "This PDF appears to be scanned (no selectable text). "
            "OCR is required before running analysis.",
            "warning",
        )
        return redirect(url_for("resume.review", resume_id=resume.id))

    jd_text = request.form.get("job_description", "").strip()
    jd_title = request.form.get("job_title", "").strip() or "Target Role"
    jd_company = request.form.get("company", "").strip()

    jd_record = None
    if jd_text:
        jd_record = JobDescription(
            user_id=current_user.id,
            title=jd_title,
            company=jd_company,
            raw_text=jd_text,
        )
        db.session.add(jd_record)
        db.session.flush()

    result, source_label = analyze_resume(
        resume_text=resume.extracted_text,
        sections=resume.sections,
        jd_text=jd_text,
        api_key=current_app.config.get("GEMINI_API_KEY"),
        model=current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash"),
        mode=current_user.preferred_ai_mode or "auto",
    )

    job_match_score = None
    if result.get("job_match"):
        job_match_score = result["job_match"]["match_percentage"]

    analysis = ResumeAnalysis(
        user_id=current_user.id,
        resume_id=resume.id,
        job_description_id=jd_record.id if jd_record else None,
        overall_score=result["overall_score"],
        job_match_score=job_match_score,
        analysis_source=source_label,
        result_json=json.dumps(result),
    )
    db.session.add(analysis)
    db.session.commit()

    flash("Analysis complete! Review your personalized insights below.", "success")
    return redirect(url_for("analysis.view", analysis_id=analysis.id))


@analysis_bp.route("/analysis/<int:analysis_id>")
@login_required
def view(analysis_id: int):
    """Display the full interactive analysis report."""
    analysis = _get_or_404(ResumeAnalysis, analysis_id)
    if analysis.user_id != current_user.id:
        abort(403)

    return render_template(
        "results.html",
        analysis=analysis,
        resume=analysis.resume,
        jd=analysis.job_description,
        data=analysis.result,
    )


@analysis_bp.route("/history")
@login_required
def history():
    """List all previous resume analyses belonging to the current user."""
    analyses = (
        ResumeAnalysis.query.filter_by(user_id=current_user.id)
        .order_by(ResumeAnalysis.created_at.desc())
        .all()
    )
    return render_template("history.html", analyses=analyses)


@analysis_bp.route("/compare")
@login_required
def compare():
    """Compare two analysis versions side by side."""
    a_id = request.args.get("a", type=int)
    b_id = request.args.get("b", type=int)

    all_analyses = (
        ResumeAnalysis.query.filter_by(user_id=current_user.id)
        .order_by(ResumeAnalysis.created_at.desc())
        .all()
    )

    if not a_id and len(all_analyses) >= 1:
        a_id = all_analyses[0].id
    if not b_id and len(all_analyses) >= 2:
        b_id = all_analyses[1].id

    analysis_a = None
    analysis_b = None
    if a_id:
        analysis_a = ResumeAnalysis.query.filter_by(id=a_id, user_id=current_user.id).first()
    if b_id:
        analysis_b = ResumeAnalysis.query.filter_by(id=b_id, user_id=current_user.id).first()

    score_delta = None
    shared_skills = []
    only_a = []
    only_b = []
    if analysis_a and analysis_b:
        score_delta = analysis_a.overall_score - analysis_b.overall_score
        skills_a = set(analysis_a.result.get("technical_skills", []))
        skills_b = set(analysis_b.result.get("technical_skills", []))
        shared_skills = sorted(skills_a & skills_b)
        only_a = sorted(skills_a - skills_b)
        only_b = sorted(skills_b - skills_a)

    return render_template(
        "compare.html",
        all_analyses=all_analyses,
        analysis_a=analysis_a,
        analysis_b=analysis_b,
        score_delta=score_delta,
        shared_skills=shared_skills,
        only_a=only_a,
        only_b=only_b,
    )


@analysis_bp.route("/analysis/<int:analysis_id>/delete", methods=["POST"])
@login_required
def delete(analysis_id: int):
    """Delete an analysis report owned by the current user."""
    analysis = _get_or_404(ResumeAnalysis, analysis_id)
    if analysis.user_id != current_user.id:
        abort(403)

    db.session.delete(analysis)
    db.session.commit()
    flash("Analysis report deleted.", "info")
    return redirect(url_for("analysis.history"))


@analysis_bp.route("/analysis/<int:analysis_id>/pdf")
@login_required
def download_pdf(analysis_id: int):
    """Generate and download a formatted PDF report via ReportLab."""
    analysis = _get_or_404(ResumeAnalysis, analysis_id)
    if analysis.user_id != current_user.id:
        abort(403)

    pdf_buffer = generate_analysis_pdf(
        analysis=analysis,
        resume=analysis.resume,
        job_description=analysis.job_description,
    )
    filename = f"ResumeRank_Report_{analysis.id}.pdf"
    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf",
    )
