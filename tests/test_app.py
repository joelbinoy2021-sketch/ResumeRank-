"""
End-to-end automated tests for ResumeRank.

Run with:
    python -m unittest discover -s tests -v
"""

import io
import os
import shutil
import tempfile
import unittest

from reportlab.pdfgen import canvas

from app import create_app
from config import TestConfig
from models import Resume, ResumeAnalysis, User, db


def _make_sample_pdf(lines):
    """Create a real text-based PDF in memory for upload testing."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 780
    for line in lines:
        c.drawString(50, y, line)
        y -= 18
    c.save()
    buf.seek(0)
    return buf


class ResumeRankTestCase(unittest.TestCase):
    def setUp(self):
        self.upload_dir = tempfile.mkdtemp(prefix="resumerank_test_")

        class LocalTestConfig(TestConfig):
            UPLOAD_FOLDER = self.upload_dir
            GEMINI_API_KEY = ""  # Test deterministic local analyzer

        self.app = create_app(LocalTestConfig)
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        shutil.rmtree(self.upload_dir, ignore_errors=True)

    def _register(self, name="Alex Rivera", email="alex@example.com", password="Password123!"):
        return self.client.post(
            "/register",
            data={
                "full_name": name,
                "email": email,
                "target_role": "Python Developer",
                "password": password,
                "confirm_password": password,
            },
            follow_redirects=True,
        )

    def _sample_resume_pdf(self):
        return _make_sample_pdf([
            "Alex Rivera",
            "alex@example.com | +1 555 234 5678 | github.com/alexrivera",
            "Professional Summary",
            "Full-stack Python developer focused on clean Flask web applications.",
            "Technical Skills",
            "Python, Flask, SQL, SQLite, HTML, CSS, JavaScript, Git, Communication, Teamwork",
            "Work Experience",
            "Software Intern - Acme Corp",
            "Built REST API endpoints and improved query speed by 30% for 500+ users.",
            "Projects",
            "ResumeRank - Implemented PDF parsing and dashboard analytics using Bootstrap.",
            "Education",
            "B.S. Computer Science, State University, 2025",
            "Certifications",
            "Python Fundamentals Certificate",
        ])

    def test_landing_page_and_auth_protection(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Make Your Resume", res.data)
        self.assertIn(b"Job-Ready.", res.data)

        # Unauthenticated dashboard should redirect to login
        dash = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(dash.status_code, 302)
        self.assertIn("/login", dash.headers["Location"])

    def test_full_resume_workflow_and_pdf_export(self):
        # Register & verify password hashing
        reg = self._register()
        self.assertEqual(reg.status_code, 200)
        self.assertIn(b"Welcome back, Alex", reg.data)

        with self.app.app_context():
            user = User.query.filter_by(email="alex@example.com").first()
            self.assertIsNotNone(user)
            self.assertNotEqual(user.password_hash, "Password123!")
            self.assertTrue(user.check_password("Password123!"))

        # Upload a real PDF resume
        pdf_buf = self._sample_resume_pdf()
        upload_res = self.client.post(
            "/analyze",
            data={"resume_file": (pdf_buf, "alex_resume.pdf")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(upload_res.status_code, 200)
        self.assertIn(b"Text Ready", upload_res.data)
        self.assertIn(b"Technical Skills", upload_res.data)

        with self.app.app_context():
            resume = Resume.query.first()
            self.assertIsNotNone(resume)
            self.assertFalse(resume.is_scanned)
            resume_id = resume.id

        # Run analysis with a Job Description
        jd = (
            "We are hiring a Python Developer skilled in Python, Flask, SQL, "
            "Docker, PostgreSQL, and AWS with strong communication and teamwork."
        )
        run_res = self.client.post(
            f"/resumes/{resume_id}/run",
            data={
                "job_title": "Backend Python Developer",
                "company": "Beta Tech",
                "job_description": jd,
            },
            follow_redirects=True,
        )
        self.assertEqual(run_res.status_code, 200)
        self.assertIn(b"Job Description Match", run_res.data)
        self.assertIn(b"Docker", run_res.data)
        self.assertIn(b"Skills Gap Learning Roadmap", run_res.data)
        self.assertIn(b"Before &amp; After", run_res.data)

        with self.app.app_context():
            analysis = ResumeAnalysis.query.first()
            self.assertIsNotNone(analysis)
            self.assertGreater(analysis.overall_score, 0)
            self.assertIsNotNone(analysis.job_match_score)
            analysis_id = analysis.id

        # Run a second analysis to test Compare Versions
        self.client.post(
            f"/resumes/{resume_id}/run",
            data={"job_description": ""},
            follow_redirects=True,
        )
        cmp_res = self.client.get("/compare")
        self.assertEqual(cmp_res.status_code, 200)
        self.assertIn(b"Score Difference", cmp_res.data)

        # Download PDF report
        pdf_res = self.client.get(f"/analysis/{analysis_id}/pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res.mimetype, "application/pdf")
        self.assertTrue(pdf_res.data.startswith(b"%PDF"))

        # Verify History & Dashboard show records
        self.assertIn(b"alex_resume.pdf", self.client.get("/history").data)
        self.assertIn(b"alex_resume.pdf", self.client.get("/dashboard").data)

        # Verify cross-user isolation
        self.client.get("/logout")
        self._register(name="Jordan Lee", email="jordan@example.com", password="Password123!")
        blocked = self.client.get(f"/analysis/{analysis_id}", follow_redirects=False)
        self.assertEqual(blocked.status_code, 302)  # 403 handler redirects to dashboard

    def test_scanned_pdf_detection(self):
        self._register()
        # Blank PDF simulates a scanned image PDF with no selectable text
        empty_pdf = _make_sample_pdf([])
        res = self.client.post(
            "/analyze",
            data={"resume_file": (empty_pdf, "scanned.pdf")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"OCR", res.data)

    def test_invalid_file_type_rejected(self):
        self._register()
        fake = io.BytesIO(b"not an allowed resume")
        res = self.client.post(
            "/analyze",
            data={"resume_file": (fake, "resume.exe")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Invalid file type", res.data)

    def test_health_endpoint_and_security_headers(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["status"], "ok")
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(res.headers.get("X-Frame-Options"), "SAMEORIGIN")

    def test_docx_and_txt_upload(self):
        from docx import Document

        self._register()

        # Test .txt upload
        txt_buf = io.BytesIO(
            (
                "Alex Rivera\nalex@example.com\n"
                "Professional Summary\nPython developer building Flask apps.\n"
                "Technical Skills\nPython, Flask, SQL, Git\n"
            ).encode("utf-8")
        )
        txt_res = self.client.post(
            "/analyze",
            data={"resume_file": (txt_buf, "resume.txt")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(txt_res.status_code, 200)
        self.assertIn(b"Text Ready", txt_res.data)

        # Test .docx upload
        doc = Document()
        doc.add_paragraph("Alex Rivera")
        doc.add_paragraph("alex@example.com")
        doc.add_paragraph("Technical Skills")
        doc.add_paragraph("Python, SQL, Flask, Docker, Communication")
        docx_buf = io.BytesIO()
        doc.save(docx_buf)
        docx_buf.seek(0)
        docx_res = self.client.post(
            "/analyze",
            data={"resume_file": (docx_buf, "resume.docx")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(docx_res.status_code, 200)
        self.assertIn(b"Text Ready", docx_res.data)

    def test_delete_account_and_data(self):
        self._register(email="delete_me@example.com")
        del_res = self.client.post(
            "/account/delete",
            data={"confirm_email": "delete_me@example.com"},
            follow_redirects=True,
        )
        self.assertEqual(del_res.status_code, 200)
        self.assertIn(b"permanently deleted", del_res.data)
        with self.app.app_context():
            self.assertIsNone(User.query.filter_by(email="delete_me@example.com").first())


if __name__ == "__main__":
    unittest.main()
