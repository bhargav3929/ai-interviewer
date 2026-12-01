import json

import psycopg
from groq import Groq

from config import DATABASE_URL, GROQ_API_KEY

SYSTEM_PROMPT = """
Compare the job description with the resume only. Do not use interview answers
or interview scores to calculate the job match. Return only a JSON object with:
match_percent (integer from 0 to 100), missing_skills (3 to 6 skill names
explicitly in the job description that the resume does not demonstrate), and
project_line (one resume-style bullet starting with "Project idea to build:"
that suggests implementing a project for the biggest missing skill; do not
claim the candidate has already completed it).
"""


def build_scorecard(
    session_id: str, jd_text: str, resume_text: str
) -> dict[str, object]:
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is missing. Add it to your .env file.")

    with psycopg.connect(DATABASE_URL) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT question, answer, score, gaps
                FROM answers
                WHERE session_id = %s
                ORDER BY id
                """,
                (session_id,),
            )
            rows = cursor.fetchall()

    if not rows:
        raise ValueError(f"No answers found for session {session_id}.")
    if any(not isinstance(row[2], int) or not 0 <= row[2] <= 10 for row in rows):
        raise ValueError("Stored answer scores must be integers from 0 to 10.")

    per_question = [
        {"question": row[0], "answer": row[1], "score": row[2], "gaps": row[3]}
        for row in rows
    ]
    interview_score = sum(row["score"] for row in per_question) / len(per_question) * 10

    # Ask for job match using only the JD and resume, not interview answers.
    client = Groq(api_key=GROQ_API_KEY)
    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Job description:\n{jd_text}\n\nResume:\n{resume_text}",
            },
        ],
    )
    response_text = response.choices[0].message.content
    if response_text is None:
        raise ValueError("Groq returned an empty scorecard response.")

    response_text = response_text.strip()
    if response_text.startswith("```"):
        response_text = response_text.removeprefix("```").removesuffix("```").strip()
        if response_text.lower().startswith("json"):
            response_text = response_text[4:].strip()

    result = json.loads(response_text)
    expected_fields = {"match_percent", "missing_skills", "project_line"}
    if not isinstance(result, dict) or set(result) != expected_fields:
        raise ValueError("Groq returned an unexpected scorecard format.")

    match_percent = result["match_percent"]
    if (
        isinstance(match_percent, bool)
        or not isinstance(match_percent, int)
        or not 0 <= match_percent <= 100
    ):
        raise ValueError("match_percent must be an integer from 0 to 100.")

    missing_skills = result["missing_skills"]
    if (
        not isinstance(missing_skills, list)
        or not 3 <= len(missing_skills) <= 6
        or not all(isinstance(skill, str) and skill.strip() for skill in missing_skills)
    ):
        raise ValueError("missing_skills must contain 3 to 6 skill names.")

    project_line = result["project_line"]
    if (
        not isinstance(project_line, str)
        or not project_line.startswith("Project idea to build:")
    ):
        raise ValueError("project_line must be labelled as a project idea to build.")

    return {
        "interview_score": interview_score,
        "match_percent": match_percent,
        "missing_skills": missing_skills,
        "project_line": project_line,
        "per_question": per_question,
    }
