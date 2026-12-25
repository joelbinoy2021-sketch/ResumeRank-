"""
ResumeRank – AI Resume Analyzer
Main Flask application entry point using the app factory pattern.
"""

import os

from flask import Flask, flash, jsonify, redirect, render_template, url_for
from flask_login import LoginManager
from flask_wtf.csrf import CSRFError, CSRFProtect

from config import Config
from models import User, db

csrf = CSRFProtect()


def create_app(config_class=Config) -> Flask:
    """Create, configure, and return the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Ensure upload directory exists
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    csrf.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to access your ResumeRank workspace."
    login_manager.login_message_category = "info"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Register blueprints
    from routes.analysis import analysis_bp
    from routes.auth import auth_bp
    from routes.dashboard import dashboard_bp
    from routes.resume import resume_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(resume_bp)
    app.register_blueprint(analysis_bp)

    # Security headers for production hosting (Render / HTTPS)
    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Landing page
    @app.route("/")
    def index():
        return render_template("index.html")

    # Lightweight health check for Render / uptime monitors
    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "app": "ResumeRank"}), 200

    # Friendly error handlers
    @app.errorhandler(CSRFError)
    def handle_csrf_error(_error):
        flash("Your session expired or the form token was invalid. Please try again.", "warning")
        return redirect(url_for("dashboard.index"))

    @app.errorhandler(403)
    def forbidden(_error):
        flash("You do not have permission to access that resource.", "danger")
        return redirect(url_for("dashboard.index"))

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("base.html", error_code=404, error_message="Page not found."), 404

    @app.errorhandler(413)
    def file_too_large(_error):
        max_mb = app.config.get("MAX_MB", 10)
        flash(f"File is too large. Maximum allowed resume size is {max_mb} MB.", "danger")
        return redirect(url_for("resume.upload"))

    # Create database tables automatically on first run
    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    port = int(os.environ.get("PORT", "5000"))
    app.run(debug=debug_mode, host="127.0.0.1", port=port)
