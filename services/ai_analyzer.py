"""
AI Resume Analyzer & Job Description Matcher for ResumeRank.

Uses the Gemini REST API (when GEMINI_API_KEY is configured and user mode is
'auto') to return strictly validated JSON analysis. Falls back gracefully to a
transparent, deterministic local heuristic analyzer when no API key is set or
if the API request fails.

Ethical Principles:
- Scores are always framed as estimates, never guarantees of hiring success.
- Keyword similarity is explicitly distinguished from true job suitability.
- Never invents qualifications, certifications, employment, or achievements.
- Never encourages users to falsely claim skills they do not possess.
"""

import json
import re
from typing import Dict, List, Optional, Tuple

import requests

# Curated skill taxonomy used by the local analyzer and JSON validation fallback
TECHNICAL_SKILLS_DB = [
    # Languages
    "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go", "Rust",
    "PHP", "Ruby", "Kotlin", "Swift", "SQL", "R", "Scala", "HTML", "CSS", "Bash",
    # Frameworks & Libraries
    "Flask", "Django", "FastAPI", "React", "Angular", "Vue", "Next.js", "Node.js",
    "Express", "Bootstrap", "Tailwind CSS", "Spring Boot", "ASP.NET", "jQuery",
    "Pandas", "NumPy", "Scikit-learn", "TensorFlow", "PyTorch", "Keras", "OpenCV",
    "SQLAlchemy", "LangChain", "Chart.js", "ReportLab", "Matplotlib",
    # Databases
    "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Oracle", "Firebase",
    "DynamoDB", "Elasticsearch", "Supabase",
    # Cloud & DevOps
    "AWS", "Azure", "GCP", "Google Cloud", "Docker", "Kubernetes", "Jenkins",
    "GitHub Actions", "CI/CD", "Terraform", "Linux", "Nginx", "Git", "GitHub",
    "GitLab", "Postman", "REST API", "GraphQL", "Microservices",
    # Data & Analytics
    "Power BI", "Tableau", "Excel", "Apache Spark", "Airflow", "ETL",
    "Machine Learning", "Deep Learning", "NLP", "Data Analysis", "Statistics",
    "A/B Testing", "Unit Testing", "Pytest", "Selenium", "Agile", "Scrum", "Jira",
    "Figma", "UI/UX", "Cybersecurity", "OAuth", "JWT",
]

SOFT_SKILLS_DB = [
    "Communication", "Leadership", "Teamwork", "Collaboration", "Problem Solving",
    "Critical Thinking", "Time Management", "Adaptability", "Project Management",
    "Mentoring", "Presentation", "Analytical Thinking", "Attention to Detail",
    "Stakeholder Management", "Creativity", "Self-Motivated", "Decision Making",
    "Negotiation", "Cross-Functional", "Ownership",
]

CORE_SECTIONS = [
    "Contact Information",
    "Professional Summary",
    "Education",
    "Technical Skills",
    "Work Experience",
    "Projects",
    "Certifications",
]

ACTION_VERBS = {
    "built", "developed", "designed", "implemented", "created", "led", "managed",
    "optimized", "improved", "reduced", "increased", "automated", "deployed",
    "engineered", "launched", "analyzed", "integrated", "architected", "delivered",
    "collaborated", "mentored", "tested", "resolved", "streamlined", "migrated",
}

WEAK_PHRASES = [
    "responsible for", "worked on", "helped with", "assisted in", "duties included",
    "hardworking", "team player", "passionate about", "go-getter", "etc.",
]


def _clamp_score(value, default: int = 0) -> int:
    """Safely convert a value into an integer between 0 and 100."""
    try:
        return max(0, min(100, int(round(float(value)))))
    except (TypeError, ValueError):
        return default


def _as_str_list(value) -> List[str]:
    """Ensure a JSON field is a clean list of non-empty strings."""
    if not isinstance(value, list):
        return []
    result = []
    seen = set()
    for item in value:
        s = str(item).strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            result.append(s)
    return result


def validate_analysis_payload(data: dict, has_jd: bool = False) -> dict:
    """
    Strictly validate and normalize an analysis dictionary so templates and
    PDF exports can always rely on consistent keys and types.
    """
    if not isinstance(data, dict):
        data = {}

    # Normalize skills_gap list
    raw_gap = data.get("skills_gap", [])
    clean_gap = []
    if isinstance(raw_gap, list):
        for item in raw_gap:
            if isinstance(item, dict) and item.get("skill"):
                priority = str(item.get("priority", "Medium")).title()
                if priority not in ("High", "Medium", "Low"):
                    priority = "Medium"
                clean_gap.append({
                    "skill": str(item["skill"]).strip(),
                    "priority": priority,
                    "reason": str(item.get("reason", "Mentioned in the target job description.")).strip(),
                    "suggestion": str(
                        item.get(
                            "suggestion",
                            "Build a small verifiable project or complete coursework before listing this skill.",
                        )
                    ).strip(),
                })

    # Normalize improvement examples
    raw_improvements = data.get("improvements", [])
    clean_improvements = []
    if isinstance(raw_improvements, list):
        for item in raw_improvements:
            if isinstance(item, dict):
                clean_improvements.append({
                    "section": str(item.get("section", "Resume Content")).strip(),
                    "before": str(item.get("before", "")).strip(),
                    "after": str(item.get("after", "")).strip(),
                    "why": str(item.get("why", "")).strip(),
                })

    jd_match = None
    if has_jd and isinstance(data.get("job_match"), dict):
        jm = data["job_match"]
        jd_match = {
            "match_percentage": _clamp_score(jm.get("match_percentage"), 0),
            "matching_skills": _as_str_list(jm.get("matching_skills")),
            "missing_skills": _as_str_list(jm.get("missing_skills")),
            "keyword_matches": _as_str_list(jm.get("keyword_matches")),
            "relevant_experience": str(jm.get("relevant_experience", "")).strip(),
            "suggestions": _as_str_list(jm.get("suggestions")),
            "disclaimer": (
                "Note: Keyword similarity is an indicator of overlap with the job "
                "posting — it is not the same as actual job suitability."
            ),
        }

    return {
        "overall_score": _clamp_score(data.get("overall_score"), 50),
        "score_breakdown": {
            "content_impact": _clamp_score(data.get("score_breakdown", {}).get("content_impact"), 50),
            "structure_sections": _clamp_score(data.get("score_breakdown", {}).get("structure_sections"), 50),
            "skills_clarity": _clamp_score(data.get("score_breakdown", {}).get("skills_clarity"), 50),
            "ats_readability": _clamp_score(data.get("score_breakdown", {}).get("ats_readability"), 50),
        },
        "technical_skills": _as_str_list(data.get("technical_skills")),
        "soft_skills": _as_str_list(data.get("soft_skills")),
        "education_summary": str(data.get("education_summary", "Not clearly detected.")).strip(),
        "experience_summary": str(data.get("experience_summary", "Not clearly detected.")).strip(),
        "project_analysis": str(data.get("project_analysis", "No dedicated projects section detected.")).strip(),
        "strengths": _as_str_list(data.get("strengths")),
        "weaknesses": _as_str_list(data.get("weaknesses")),
        "missing_sections": _as_str_list(data.get("missing_sections")),
        "actionable_suggestions": _as_str_list(data.get("actionable_suggestions")),
        "job_match": jd_match,
        "skills_gap": clean_gap,
        "improvements": clean_improvements,
        "score_disclaimer": (
            "This score is an automated estimate designed to help you refine your "
            "resume — it is not a guarantee of recruitment or hiring success."
        ),
        "ethics_note": (
            "ResumeRank follows ethical writing practices: never claim skills, "
            "certifications, roles, or metrics that you do not genuinely possess."
        ),
    }


def _find_skills(text: str, catalog: List[str]) -> List[str]:
    """Match skills from a catalog using word-boundary aware regex."""
    found = []
    text_lower = text.lower()
    for skill in catalog:
        s_low = skill.lower()
        # Handle special-character skills like C++, C#, Node.js, CI/CD
        pattern = r"(?<![a-z0-9])" + re.escape(s_low) + r"(?![a-z0-9])"
        if re.search(pattern, text_lower):
            found.append(skill)
    return found


def _extract_jd_keywords(jd_text: str) -> List[str]:
    """Extract significant lowercase domain words from a job description."""
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "your", "will", "have",
        "are", "you", "our", "who", "all", "can", "about", "into", "more", "their",
        "been", "also", "work", "team", "role", "experience", "years", "strong",
        "ability", "knowledge", "skills", "required", "preferred", "using", "good",
        "excellent", "looking", "candidate", "must", "should", "plus", "including",
        "job", "description", "company", "position", "responsibilities", "requirements",
    }
    words = re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.\-]{2,}\b", jd_text.lower())
    counts: Dict[str, int] = {}
    for w in words:
        w_clean = w.strip(".,-")
        if len(w_clean) >= 3 and w_clean not in stop:
            counts[w_clean] = counts.get(w_clean, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [w for w, _ in ranked[:25]]


def _run_local_analyzer(
    resume_text: str,
    sections: Dict[str, str],
    jd_text: str = "",
) -> dict:
    """
    Deterministic, transparent resume analyzer used when no Gemini API key is
    configured (or if the user selects Local Mode in Settings).
    """
    lower = resume_text.lower()
    words = re.findall(r"\b\w+\b", resume_text)
    word_count = len(words)

    tech_skills = _find_skills(resume_text, TECHNICAL_SKILLS_DB)
    soft_skills = _find_skills(resume_text, SOFT_SKILLS_DB)
    present_sections = [s for s in CORE_SECTIONS if s in sections and sections[s].strip()]
    missing_sections = [s for s in CORE_SECTIONS if s not in present_sections]

    # Check quantitative impact indicators (numbers, %, $, multipliers)
    metrics_found = re.findall(r"\b\d+(?:\.\d+)?%|\$\d+[\d,]*|\b\d+\+\s*(?:users|projects|apis|clients|hours)", lower)
    action_verbs_used = [v for v in ACTION_VERBS if re.search(rf"\b{v}\b", lower)]
    weak_phrases_found = [p for p in WEAK_PHRASES if p in lower]

    has_email = bool(re.search(r"[\w.\-+]+@[\w\-]+\.[\w.\-]+", resume_text))
    has_phone = bool(re.search(r"\+?\d[\d\s\-()]{7,}\d", resume_text))
    has_links = any(k in lower for k in ("linkedin", "github", "portfolio", "http"))

    # Component scores (0-100)
    structure_score = min(100, int((len(present_sections) / len(CORE_SECTIONS)) * 85) + (15 if has_email and has_phone else 5))
    skills_score = min(100, 25 + len(tech_skills) * 7 + len(soft_skills) * 5)
    impact_score = min(100, 30 + len(action_verbs_used) * 6 + len(metrics_found) * 10 - len(weak_phrases_found) * 6)
    impact_score = max(20, impact_score)

    readability_score = 80
    if word_count < 180:
        readability_score -= 25
    elif word_count > 1200:
        readability_score -= 15
    if has_email:
        readability_score += 10
    if has_links:
        readability_score += 10
    readability_score = _clamp_score(readability_score)

    overall_score = _clamp_score(
        structure_score * 0.28
        + skills_score * 0.27
        + impact_score * 0.27
        + readability_score * 0.18
    )

    # Strengths & weaknesses
    strengths = []
    if len(tech_skills) >= 5:
        strengths.append(f"Clear technical skill footprint ({len(tech_skills)} recognized skills found).")
    if metrics_found:
        strengths.append(f"Includes measurable outcomes ({len(metrics_found)} numeric/percentage indicator(s) detected).")
    if len(action_verbs_used) >= 4:
        strengths.append("Uses strong action verbs to describe accomplishments.")
    if has_email and has_links:
        strengths.append("Includes accessible contact details and professional profile links.")
    if "Projects" in present_sections:
        strengths.append("Includes a Projects section demonstrating hands-on work.")
    if not strengths:
        strengths.append("Document is text-readable and ready for structured refinement.")

    weaknesses = []
    if missing_sections:
        weaknesses.append(f"Missing or unrecognized section(s): {', '.join(missing_sections)}.")
    if not metrics_found:
        weaknesses.append("Few or no quantifiable metrics detected (e.g., %, time saved, scale).")
    if weak_phrases_found:
        weaknesses.append(f"Contains passive or generic wording: {', '.join(weak_phrases_found[:4])}.")
    if word_count < 200:
        weaknesses.append("Resume content appears quite brief; consider adding richer project or role context.")
    if word_count > 1100:
        weaknesses.append("Resume is fairly long; tighter bullet points improve recruiter scan speed.")
    if len(soft_skills) == 0:
        weaknesses.append("No explicit soft skills (e.g., communication, collaboration) were highlighted.")

    actionable = [
        "Add genuine, verifiable metrics (latency, accuracy, users served, hours saved) to experience and project bullets.",
        "Start each bullet point with a strong action verb (e.g., Built, Automated, Reduced, Designed).",
        "Tailor your Professional Summary to reflect the target role using only your real background.",
    ]
    if missing_sections:
        actionable.insert(0, f"Consider adding standard heading(s) for: {', '.join(missing_sections[:3])}.")
    if not has_links:
        actionable.append("Add a LinkedIn, GitHub, or portfolio link if you maintain one.")

    # Summaries
    edu_text = sections.get("Education", "")
    education_summary = (
        f"Education section detected ({len(edu_text.splitlines())} line(s)). "
        "Verify degree, institution, graduation year, and relevant coursework are clearly listed."
        if edu_text
        else "No dedicated Education section detected. Add your highest qualification and institution."
    )
    exp_text = sections.get("Work Experience", "")
    experience_summary = (
        f"Work Experience section detected ({len(exp_text.splitlines())} line(s)). "
        f"Found {len(action_verbs_used)} strong action verb(s) and {len(metrics_found)} numeric indicator(s)."
        if exp_text
        else "No dedicated Work Experience section detected. If you are a student or career switcher, emphasize internships, coursework, or projects."
    )
    proj_text = sections.get("Projects", "")
    project_analysis = (
        f"Projects section detected ({len(proj_text.splitlines())} line(s)). "
        "Make sure each project notes the problem solved, tech stack used, your specific contribution, and outcome."
        if proj_text
        else "No Projects section detected. Including 2–3 authentic projects significantly strengthens technical resumes."
    )

    # Job Description Matching & Skills Gap
    job_match = None
    skills_gap = []
    if jd_text and jd_text.strip():
        jd_tech = _find_skills(jd_text, TECHNICAL_SKILLS_DB)
        jd_soft = _find_skills(jd_text, SOFT_SKILLS_DB)
        jd_all_skills = list(dict.fromkeys(jd_tech + jd_soft))
        resume_all_lower = {s.lower() for s in tech_skills + soft_skills}

        matching_skills = [s for s in jd_all_skills if s.lower() in resume_all_lower]
        missing_skills = [s for s in jd_all_skills if s.lower() not in resume_all_lower]

        jd_keywords = _extract_jd_keywords(jd_text)
        keyword_matches = [kw for kw in jd_keywords if re.search(rf"\b{re.escape(kw)}\b", lower)]

        skill_ratio = (len(matching_skills) / len(jd_all_skills)) if jd_all_skills else 0.5
        kw_ratio = (len(keyword_matches) / len(jd_keywords)) if jd_keywords else 0.5
        match_pct = _clamp_score(skill_ratio * 70 + kw_ratio * 30)

        jd_suggestions = []
        if missing_skills:
            jd_suggestions.append(
                f"Review whether you genuinely have experience with: {', '.join(missing_skills[:5])}. "
                "If so, highlight it clearly; if not, treat it as a learning goal rather than claiming it."
            )
        jd_suggestions.append(
            "Mirror the employer's exact terminology where it accurately describes your real work."
        )
        jd_suggestions.append(
            "Place your most relevant projects and experience near the top of your resume."
        )

        job_match = {
            "match_percentage": match_pct,
            "matching_skills": matching_skills,
            "missing_skills": missing_skills,
            "keyword_matches": keyword_matches[:15],
            "relevant_experience": (
                f"Matched {len(matching_skills)} of {len(jd_all_skills)} recognized skill(s) "
                f"and {len(keyword_matches)} of {len(jd_keywords)} key terms from the job posting."
                if jd_all_skills
                else f"Matched {len(keyword_matches)} of {len(jd_keywords)} key terms from the job posting."
            ),
            "suggestions": jd_suggestions,
        }

        # Build prioritized skills gap
        for idx, skill in enumerate(missing_skills[:10]):
            is_tech = skill in jd_tech
            if idx < 3 and is_tech:
                priority = "High"
            elif idx < 6:
                priority = "Medium"
            else:
                priority = "Low"
            skills_gap.append({
                "skill": skill,
                "priority": priority,
                "reason": (
                    "Core technical skill appearing in the job description."
                    if is_tech
                    else "Interpersonal or workflow skill valued in the job description."
                ),
                "suggestion": (
                    f"Learn the fundamentals of {skill} and build a small demonstrable project before adding it to your resume."
                    if is_tech
                    else f"Reflect on real situations where you applied {skill} and describe the outcome concisely."
                ),
            })

    # Ethical before-and-after improvement examples
    improvements = [
        {
            "section": "Professional Summary",
            "before": "Hardworking software developer looking for a good opportunity to use my skills and grow in a dynamic team.",
            "after": (
                f"Software developer experienced with {', '.join(tech_skills[:3]) if tech_skills else 'modern web technologies'}, "
                "focused on building reliable, user-centered applications and collaborating in agile teams."
            ),
            "why": "Replaces generic adjectives with specific, verifiable technologies from your resume.",
        },
        {
            "section": "Project Description",
            "before": "Worked on a web application project using Python and database.",
            "after": "Built a full-stack Python web application with SQLite persistence, input validation, and responsive dashboards — [add your real user count or outcome here].",
            "why": "Leads with a strong action verb and clarifies scope without inventing metrics.",
        },
        {
            "section": "Experience Description",
            "before": "Responsible for testing features and helping developers fix bugs.",
            "after": "Collaborated with developers to test new features, document reproducible bugs, and verify fixes prior to release.",
            "why": "Converts passive phrasing ('Responsible for') into clear, active contribution.",
        },
        {
            "section": "Skills Section",
            "before": "Python, HTML, communication, teamwork, SQL, Flask, Git, problem solving",
            "after": "Languages & Frameworks: Python, SQL, Flask, HTML | Tools: Git | Collaboration: Communication, Teamwork, Problem Solving",
            "why": "Groups skills into scannable categories so recruiters and ATS tools read them quickly.",
        },
        {
            "section": "Achievement Statement",
            "before": "Improved the performance of the backend API.",
            "after": "Optimized backend API queries by refactoring database lookups — [insert your measured latency or runtime improvement, if tracked].",
            "why": "Shows the exact action taken while using a placeholder instead of fabricating numbers.",
        },
    ]

    return validate_analysis_payload(
        {
            "overall_score": overall_score,
            "score_breakdown": {
                "content_impact": impact_score,
                "structure_sections": structure_score,
                "skills_clarity": skills_score,
                "ats_readability": readability_score,
            },
            "technical_skills": tech_skills,
            "soft_skills": soft_skills,
            "education_summary": education_summary,
            "experience_summary": experience_summary,
            "project_analysis": project_analysis,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "missing_sections": missing_sections,
            "actionable_suggestions": actionable,
            "job_match": job_match,
            "skills_gap": skills_gap,
            "improvements": improvements,
        },
        has_jd=bool(jd_text and jd_text.strip()),
    )


def _call_gemini_api(
    resume_text: str,
    jd_text: str,
    api_key: str,
    model: str,
) -> dict:
    """Call Gemini REST API with structured JSON output instructions."""
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )

    jd_block = (
        f"\nJOB DESCRIPTION:\n{jd_text.strip()[:6000]}\n"
        if jd_text and jd_text.strip()
        else "\nJOB DESCRIPTION: None provided. Set job_match to null and skills_gap to [].\n"
    )

    prompt = f"""You are ResumeRank, an ethical AI career coach and resume analyst.
Analyze the resume below{(" against the job description" if jd_text.strip() else "")}.

Strict rules:
1. Return ONLY valid JSON matching the schema below.
2. NEVER invent qualifications, certifications, employment history, or achievements.
3. NEVER advise the user to falsely claim skills they do not have.
4. For before/after improvement examples, use bracketed placeholders like [insert real metric] instead of fabricating numbers.
5. Score is an estimate out of 100, not a guarantee of hiring success.

Required JSON schema:
{{
  "overall_score": integer 0-100,
  "score_breakdown": {{
    "content_impact": integer 0-100,
    "structure_sections": integer 0-100,
    "skills_clarity": integer 0-100,
    "ats_readability": integer 0-100
  }},
  "technical_skills": [string],
  "soft_skills": [string],
  "education_summary": string,
  "experience_summary": string,
  "project_analysis": string,
  "strengths": [string],
  "weaknesses": [string],
  "missing_sections": [string],
  "actionable_suggestions": [string],
  "job_match": null or {{
    "match_percentage": integer 0-100,
    "matching_skills": [string],
    "missing_skills": [string],
    "keyword_matches": [string],
    "relevant_experience": string,
    "suggestions": [string]
  }},
  "skills_gap": [
    {{
      "skill": string,
      "priority": "High" | "Medium" | "Low",
      "reason": string,
      "suggestion": string
    }}
  ],
  "improvements": [
    {{
      "section": string,
      "before": string,
      "after": string,
      "why": string
    }}
  ]
}}

RESUME TEXT:
{resume_text.strip()[:9000]}
{jd_block}
"""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    response = requests.post(endpoint, json=payload, timeout=30)
    response.raise_for_status()
    body = response.json()

    text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
    # Strip markdown code fences if a model ever includes them
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
    parsed = json.loads(text)
    return validate_analysis_payload(parsed, has_jd=bool(jd_text and jd_text.strip()))


def analyze_resume(
    resume_text: str,
    sections: Dict[str, str],
    jd_text: str = "",
    api_key: Optional[str] = None,
    model: str = "gemini-2.0-flash",
    mode: str = "auto",
) -> Tuple[dict, str]:
    """
    Analyze a resume (and optional job description).

    Returns:
        (validated_result_dict, source_label_str)
    """
    use_gemini = bool(api_key) and mode != "local"
    if use_gemini:
        try:
            result = _call_gemini_api(resume_text, jd_text, api_key, model)
            return result, f"Gemini AI ({model})"
        except Exception:
            # Graceful fallback keeps the app usable even if API quota/network fails
            result = _run_local_analyzer(resume_text, sections, jd_text)
            return result, "Local Heuristic Analyzer (Gemini unavailable)"

    result = _run_local_analyzer(resume_text, sections, jd_text)
    label = (
        "Local Heuristic Analyzer (User Selected)"
        if mode == "local"
        else "Local Heuristic Analyzer (Add GEMINI_API_KEY in .env for live AI)"
    )
    return result, label
