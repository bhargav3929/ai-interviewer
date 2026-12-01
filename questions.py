import json
from pathlib import Path

from groq import Groq

import ingest
import store
from config import GROQ_API_KEY

PROJECT_DIR = Path(__file__).resolve().parent


def generate_questions(
    jd_text: str, resume_text: str, n: int = 8
) -> list[dict[str, str]]:
    # Find the JD sections most relevant to the job description.
    retrieved_chunks = store.search(jd_text[:1000], k=4)
    retrieved_text = "\n\n".join(
        f"Source: {item['source']}\n{item['chunk']}" for item in retrieved_chunks
    )

    # Give the model the job, candidate, and retrieved context in one prompt.
    prompt = f"""
Create exactly {n} interview questions for THIS job and THIS candidate.
Mix technical questions with questions about the candidate's projects.
Tie every question to a skill explicitly named in the job description.
Return only a JSON array of objects with exactly two string fields: "question" and "skill".

Job description:
{jd_text}

Relevant stored job description chunks:
{retrieved_text}

Candidate resume:
{resume_text}
"""

    client = Groq(api_key=GROQ_API_KEY)
    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[{"role": "user", "content": prompt}],
    )
    response_text = response.choices[0].message.content
    if response_text is None:
        raise ValueError("Groq returned an empty response.")

    # Remove optional Markdown fences before reading the JSON.
    response_text = response_text.strip()
    if response_text.startswith("```"):
        response_text = response_text.removeprefix("```").removesuffix("```").strip()
        if response_text.lower().startswith("json"):
            response_text = response_text[4:].strip()

    questions = json.loads(response_text)
    if not isinstance(questions, list) or len(questions) != n:
        raise ValueError(f"Expected exactly {n} questions from Groq.")
    if any(
        not isinstance(item, dict)
        or set(item) != {"question", "skill"}
        or not all(isinstance(item[key], str) for key in ("question", "skill"))
        for item in questions
    ):
        raise ValueError("Each question must contain only string question and skill fields.")
    return questions


if __name__ == "__main__":
    jd_path = PROJECT_DIR / "data" / "jds" / "evnek_junior_generative_ai_engineer.txt"
    resume_path = PROJECT_DIR / "data" / "demo_resume.pdf"
    jd_text = jd_path.read_text(encoding="utf-8")
    resume_text = ingest.read_resume(resume_path)

    for number, item in enumerate(generate_questions(jd_text, resume_text), start=1):
        print(f"{number}. [{item['skill']}] {item['question']}")
