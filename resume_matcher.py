from PyPDF2 import PdfReader
import re

skills_db = [
    "python", "java", "sql", "nlp",
    "machine learning", "data structures",
    "git", "flask", "api"
]

education_keywords = {
    "btech": ["btech", "b.tech", "bachelor of technology", "engineering"],
    "mtech": ["mtech", "m.tech", "master of technology"],
    "bca": ["bca", "bachelor of computer applications"],
    "mca": ["mca", "master of computer applications"],
    "graduate": ["graduate", "bachelor", "degree"],
    "post graduate": ["post graduate", "postgraduate", "masters", "master"]
}

def extract_text(file):
    reader = PdfReader(file)
    text = ""

    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + " "

    return text.lower()

def extract_experience_years(resume):
    patterns = [
        r"(\d+)\+?\s*(years|year|yrs|yr)",
        r"experience\s*[:\-]?\s*(\d+)",
        r"(\d+)\s*(years|year|yrs|yr)\s*of\s*experience"
    ]

    years = []

    for pattern in patterns:
        matches = re.findall(pattern, resume)

        for match in matches:
            if isinstance(match, tuple):
                years.append(int(match[0]))
            else:
                years.append(int(match))

    return max(years) if years else 0

def education_matches(resume, required_education):
    required = required_education.lower().strip()

    if not required:
        return True

    related_words = education_keywords.get(required, [required])
    return any(word in resume for word in related_words)

def match_resume(resume, job):
    job_description = job["description"].lower()
    required_experience = int(job["experience_years"])
    required_education = job["education"].lower()

    required_skills = [skill for skill in skills_db if skill in job_description]
    found_skills = [skill for skill in required_skills if skill in resume]
    missing = list(set(required_skills) - set(found_skills))

    skill_score = (len(found_skills) / len(required_skills)) * 60 if required_skills else 0

    resume_experience = extract_experience_years(resume)
    experience_passed = resume_experience >= required_experience
    experience_score = 25 if experience_passed else 0

    if not experience_passed:
        missing.append(f"minimum {required_experience} years experience")

    education_passed = education_matches(resume, required_education)
    education_score = 15 if education_passed else 0

    if not education_passed:
        missing.append(required_education)

    total_score = round(skill_score + experience_score + education_score, 2)

    return {
        "score": total_score,
        "found": found_skills,
        "missing": missing,
        "resume_experience": resume_experience,
        "experience_passed": experience_passed,
        "education_passed": education_passed
    }