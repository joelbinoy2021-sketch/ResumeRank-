"""
Resume Upload & Text Extraction routes for ResumeRank.

Supports secure PDF (.pdf), Word (.docx), and plain-text (.txt) uploads,
validation, section detection, and graceful OCR handling for scanned PDFs.
"""

import json
import os
import uuid

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from models import Resume, db
from services.pdf_extractor import extract_text_from_resume

resume_bp = Blueprint("resume", __name__)


def _get_extension(filename: str) -> str:
    """Return lowercase extension without leading dot, or empty string."""
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()


def _allowed_file(filename: str) -> bool:
    """Return True if the uploaded file has a permitted extension."""
    allowed = current_app.config.get("ALLOWED_EXTENSIONS", {"pdf", "docx", "txt"})
    return _get_extension(filename) in allowed


def _is_pdf_magic_bytes(file_stream) -> bool:
    """Verify a PDF upload actually starts with the %PDF magic header."""
    header = file_stream.read(5)
    file_stream.seek(0)
    return header.startswith(b"%PDF")


def _get_resume_or_404(resume_id: int) -> Resume:
    """SQLAlchemy 2.0-compatible primary-key lookup."""
    resume = db.session.get(Resume, resume_id)
    if not resume:
        abort(404)
    return resume


@resume_bp.route("/analyze", methods=["GET", "POST"])
@login_required
def upload():
    """Upload a resume (.pdf, .docx, .txt), extract text, and preview sections."""
    existing_resumes = (
        Resume.query.filter_by(user_id=current_user.id)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )

    if request.method == "POST":
        if "resume_file" not in request.files:
            flash("Please select a resume file to upload.", "danger")
            return redirect(url_for("resume.upload"))

        file = request.files["resume_file"]
        if not file or not file.filename:
            flash("No file selected. Please choose a PDF, DOCX, or TXT resume.", "danger")
            return redirect(url_for("resume.upload"))

        if not _allowed_file(file.filename):
            flash("Invalid file type. Only PDF (.pdf), Word (.docx), and Text (.txt) files are accepted.", "danger")
            return redirect(url_for("resume.upload"))

        ext = _get_extension(file.filename)
        if ext == "pdf" and not _is_pdf_magic_bytes(file.stream):
            flash("This file does not appear to be a valid PDF document.", "danger")
            return redirect(url_for("resume.upload"))

        safe_original = secure_filename(file.filename) or f"resume.{ext}"
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        upload_dir = current_app.config["UPLOAD_FOLDER"]
        os.makedirs(upload_dir, exist_ok=True)
        save_path = os.path.join(upload_dir, unique_name)

        file.save(save_path)
        file_size = os.path.getsize(save_path)

        try:
            extraction = extract_text_from_resume(
                save_path,
                api_key=current_app.config.get("GEMINI_API_KEY") if current_user.preferred_ai_mode != "local" else None,
                model=current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash"),
            )
        except Exception as exc:
            if os.path.exists(save_path):
                os.remove(save_path)
            flash(f"Could not extract text from resume: {exc}", "danger")
            return redirect(url_for("resume.upload"))

        resume = Resume(
            user_id=current_user.id,
            original_filename=safe_original,
            stored_filename=unique_name,
            file_size=file_size,
            page_count=extraction["page_count"],
            extracted_text=extraction["text"],
            sections_json=json.dumps(extraction["sections"]),
            is_scanned=extraction["is_scanned"],
        )
        db.session.add(resume)
        db.session.commit()

        if extraction["is_scanned"]:
            flash(extraction["warning"], "warning")
        else:
            flash(
                f"Uploaded '{safe_original}' and extracted {len(extraction['text'].split())} "
                f"words using {extraction['engine']}. Review below and run your analysis!",
                "success",
            )
        return redirect(url_for("resume.review", resume_id=resume.id))

    return render_template("upload.html", existing_resumes=existing_resumes)


@resume_bp.route("/resumes/<int:resume_id>/review")
@login_required
def review(resume_id: int):
    """Display extracted resume text and detected sections before AI analysis."""
    resume = _get_resume_or_404(resume_id)
    if resume.user_id != current_user.id:
        abort(403)

    return render_template(
        "upload.html",
        selected_resume=resume,
        existing_resumes=(
            Resume.query.filter_by(user_id=current_user.id)
            .order_by(Resume.uploaded_at.desc())
            .all()
        ),
    )


@resume_bp.route("/resumes/<int:resume_id>/delete", methods=["POST"])
@login_required
def delete(resume_id: int):
    """Securely delete a user-owned resume and its stored file."""
    resume = _get_resume_or_404(resume_id)
    if resume.user_id != current_user.id:
        abort(403)

    file_path = os.path.join(current_app.config["UPLOAD_FOLDER"], resume.stored_filename)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError:
            pass

    db.session.delete(resume)
    db.session.commit()
    flash("Resume deleted from your account.", "info")
    return redirect(url_for("resume.upload"))
