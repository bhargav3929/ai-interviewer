import json
from pathlib import Path

import psycopg
from groq import Groq

import ingest
import questions
from config import DATABASE_URL, GROQ_API_KEY

PROJECT_DIR = Path(__file__).resolve().parent

SAVE_ANSWER_TOOL = {
    "type": "function",
    "function": {
        "name": "save_interview_answer",
        "description": "Return the evaluation fields for one interview answer.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "answer": {"type": "string"},
                "score": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10,
                },
                "gaps": {
                    "type": "string",
                    "description": "Missing concepts, separated by commas.",
                },
            },
            "required": ["question", "answer", "score", "gaps"],
            "additionalProperties": False,
        },
    },
}

CREATE_ANSWERS_TABLE = """
CREATE TABLE IF NOT EXISTS answers (
    id serial primary key,
    session_id text,
    question text,
    answer text,
    score int,
    gaps text,
    created_at timestamptz default now()
)
"""

SYSTEM_PROMPT = """
You are a strict technical interviewer. Evaluate only the candidate's answer
to the question. Use the same 0-10 rubric every time:
0: no answer or wholly incorrect; 1-3: mostly incorrect or vague;
4-6: partly correct but missing important details; 7-8: correct, relevant,
and reasonably detailed; 9-10: accurate, relevant, technically deep, and clear.
Consider correctness, relevance, technical depth, and clarity together.
Identify missing concepts in a comma-separated string, or use "None".
Copy the question and answer exactly, and call the required function once.
"""


def connect_db():
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is missing. Add it to your .env file.")

    connection = psycopg.connect(DATABASE_URL)
    # Create the table the first time this script connects.
    with connection.cursor() as cursor:
        cursor.execute(CREATE_ANSWERS_TABLE)
    connection.commit()
    return connection


def evaluate_and_save(
    session_id: str, question: str, answer: str
) -> dict[str, str | int]:
    # Force the model to return its evaluation through the structured tool.
    client = Groq(api_key=GROQ_API_KEY)
    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Interview question:\n{question}\n\nCandidate answer:\n{answer}",
            },
        ],
        tools=[SAVE_ANSWER_TOOL],
        tool_choice={
            "type": "function",
            "function": {"name": "save_interview_answer"},
        },
    )

    if not response.choices:
        raise ValueError("Groq returned no response choices.")
    tool_calls = response.choices[0].message.tool_calls
    if not tool_calls or len(tool_calls) != 1:
        raise ValueError("Groq did not return exactly one save_interview_answer call.")
    tool_call = tool_calls[0]
    if tool_call.function.name != "save_interview_answer":
        raise ValueError("Groq returned an unexpected function call.")

    arguments = json.loads(tool_call.function.arguments)
    expected_fields = {"question", "answer", "score", "gaps"}
    if not isinstance(arguments, dict) or set(arguments) != expected_fields:
        raise ValueError("The function call returned an unexpected set of fields.")
    if arguments["question"] != question or arguments["answer"] != answer:
        raise ValueError("The function call changed the submitted question or answer.")
    if not isinstance(arguments["gaps"], str):
        raise ValueError("The function call gaps must be a string.")
    score = arguments["score"]
    if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 10:
        raise ValueError("The function call score must be an integer from 0 to 10.")

    record = {
        "session_id": session_id,
        "question": question,
        "answer": answer,
        "score": score,
        "gaps": arguments["gaps"],
    }

    # Only Python inserts the validated values into PostgreSQL.
    with connect_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO answers (session_id, question, answer, score, gaps)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    record["session_id"],
                    record["question"],
                    record["answer"],
                    record["score"],
                    record["gaps"],
                ),
            )
    return record


if __name__ == "__main__":
    jd_path = (
        PROJECT_DIR
        / "data"
        / "jds"
        / "evnek_junior_generative_ai_engineer.txt"
    )
    resume_path = PROJECT_DIR / "data" / "demo_resume.pdf"
    jd_text = jd_path.read_text(encoding="utf-8")
    resume_text = ingest.read_resume(resume_path)
    generated_questions = questions.generate_questions(jd_text, resume_text, n=3)

    candidate_answers = [
        "I would split documents into chunks, embed them, retrieve relevant chunks "
        "with cosine similarity in pgvector, and include those chunks in the prompt. "
        "I would also test retrieval quality with sample questions.",
        "RAG is when the AI searches the internet. I would store everything in a "
        "database and let the model decide what to do.",
        "I do not know.",
    ]

    for item, candidate_answer in zip(generated_questions, candidate_answers):
        result = evaluate_and_save("demo", item["question"], candidate_answer)
        print(f"Question: {result['question']}")
        print(f"Score: {result['score']}")
        print(f"Gaps: {result['gaps']}\n")

    with connect_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT count(*) FROM answers WHERE session_id = %s",
                ("demo",),
            )
            print(f"Answers saved for demo: {cursor.fetchone()[0]}")
