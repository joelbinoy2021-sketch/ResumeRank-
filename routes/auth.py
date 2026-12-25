"""
Authentication, Profile, and Settings routes for ResumeRank.

Uses Flask-Login for session management and Werkzeug password hashing.
"""

import os
import re
from urllib.parse import urlparse

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from models import User, db

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _is_safe_next_url(target: str) -> bool:
    """Prevent open-redirect vulnerabilities on login redirects."""
    if not target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == "" and target.startswith("/")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user account."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        target_role = request.form.get("target_role", "").strip()

        errors = []
        if len(full_name) < 2:
            errors.append("Please enter your full name (at least 2 characters).")
        if not EMAIL_REGEX.match(email):
            errors.append("Please enter a valid email address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters long.")
        if password != confirm:
            errors.append("Passwords do not match.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "register.html",
                form_data={"full_name": full_name, "email": email, "target_role": target_role},
            )

        user = User(full_name=full_name, email=email, target_role=target_role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash(f"Welcome to ResumeRank, {user.full_name}! Your account is ready.", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("register.html", form_data={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("login.html", email=email)

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next", "")
        if _is_safe_next_url(next_page):
            return redirect(next_page)
        return redirect(url_for("dashboard.index"))

    return render_template("login.html", email="")


@auth_bp.route("/logout")
@login_required
def logout():
    """Log out the current user."""
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("index"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and edit user profile details."""
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        target_role = request.form.get("target_role", "").strip()
        experience_level = request.form.get("experience_level", "Entry-Level").strip()

        if len(full_name) < 2:
            flash("Full name must be at least 2 characters.", "danger")
        else:
            current_user.full_name = full_name
            current_user.target_role = target_role
            current_user.experience_level = experience_level
            db.session.commit()
            flash("Profile updated successfully.", "success")
            return redirect(url_for("auth.profile"))

    return render_template("profile.html")


@auth_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    """Manage AI engine preference and password security."""
    ai_configured = bool(current_app.config.get("GEMINI_API_KEY"))

    if request.method == "POST":
        action = request.form.get("action", "preferences")

        if action == "preferences":
            mode = request.form.get("preferred_ai_mode", "auto")
            if mode not in ("auto", "local"):
                mode = "auto"
            current_user.preferred_ai_mode = mode
            db.session.commit()
            flash("Analysis preferences saved.", "success")
            return redirect(url_for("auth.settings"))

        if action == "password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not current_user.check_password(current_pw):
                flash("Your current password is incorrect.", "danger")
            elif len(new_pw) < 8:
                flash("New password must be at least 8 characters long.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            else:
                current_user.set_password(new_pw)
                db.session.commit()
                flash("Password changed successfully.", "success")
                return redirect(url_for("auth.settings"))

    return render_template("settings.html", ai_configured=ai_configured)


@auth_bp.route("/account/delete", methods=["POST"])
@login_required
def delete_account():
    """Permanently delete the current user, their uploaded files, and all analyses."""
    confirm_email = request.form.get("confirm_email", "").strip().lower()
    if confirm_email != current_user.email.lower():
        flash("Please type your exact email address to confirm account deletion.", "danger")
        return redirect(url_for("auth.settings"))

    # Remove uploaded resume files from disk
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    for resume in list(current_user.resumes):
        file_path = os.path.join(upload_dir, resume.stored_filename)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass

    user = current_user._get_current_object()
    logout_user()
    db.session.delete(user)
    db.session.commit()
    flash("Your account and all associated resume data have been permanently deleted.", "info")
    return redirect(url_for("index"))
