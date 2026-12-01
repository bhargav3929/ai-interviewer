import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import ingest
import interview
import questions
import scorecard
import store

PROJECT_DIR = Path(__file__).resolve().parent
JD_PATH = PROJECT_DIR / "data" / "jds" / "evnek_junior_generative_ai_engineer.txt"
RESUME_PATH = PROJECT_DIR / "data" / "demo_resume.pdf"
SESSION_ID = "test"

jd_text = JD_PATH.read_text(encoding="utf-8")
resume_text = ""
generated_questions: list[dict[str, str]] = []


class TestFailure(Exception):
    pass


class FakeQuestionGroq:
    def __init__(self, api_key: str):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create)
        )

    def create(self, **kwargs):
        prompt = kwargs["messages"][0]["content"]
        match = re.search(r"Create exactly (\d+)", prompt)
        if match is None:
            raise TestFailure("Question prompt did not include the requested count")
        count = int(match.group(1))
        items = [
            {"question": f"How would you apply RAG in this role? {number}", "skill": "RAG"}
            for number in range(1, count + 1)
        ]
        message = SimpleNamespace(content=json.dumps(items))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def fake_evaluation_client(question: str, answer: str, score: int):
    arguments = {
        "question": question,
        "answer": answer,
        "score": score,
        "gaps": "retrieval evaluation" if score else "RAG, embeddings",
    }
    tool_call = SimpleNamespace(
        function=SimpleNamespace(
            name="save_interview_answer",
            arguments=json.dumps(arguments),
        )
    )
    message = SimpleNamespace(tool_calls=[tool_call])
    response = SimpleNamespace(choices=[SimpleNamespace(message=message)])
    return SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: response)
        )
    )


class FakeScorecardGroq:
    def __init__(self, api_key: str):
        content = json.dumps(
            {
                "match_percent": 76,
                "missing_skills": ["RAG", "Vector search", "Evaluation"],
                "project_line": (
                    "Project idea to build: Create a small RAG search evaluator."
                ),
            }
        )
        message = SimpleNamespace(content=content)
        response = SimpleNamespace(choices=[SimpleNamespace(message=message)])
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: response)
        )


def delete_test_rows() -> None:
    with interview.connect_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM answers WHERE session_id = %s",
                (SESSION_ID,),
            )


def run_case(name: str, test) -> bool:
    try:
        reason = test()
    except TestFailure as error:
        print(f"FAIL: {name} — {error}")
        return False
    except Exception as error:
        print(f"FAIL: {name} — {type(error).__name__}")
        return False
    print(f"PASS: {name} — {reason}")
    return True


def test_upload_resume() -> str:
    global resume_text
    resume_text = ingest.read_resume(RESUME_PATH)
    if not resume_text.strip():
        raise TestFailure("PDF extraction returned no text")
    return "PDF text was extracted for the interview flow"


def test_generate_questions() -> str:
    global generated_questions
    with patch("questions.Groq", FakeQuestionGroq):
        generated_questions = questions.generate_questions(
            jd_text, resume_text, n=3
        )
    if len(generated_questions) != 3:
        raise TestFailure("Expected three validated question/skill objects")
    return "three question/skill objects passed JSON validation"


def test_answer_scored_and_saved() -> str:
    question = generated_questions[0]["question"]
    answer = "I would retrieve relevant chunks and assess whether they support the answer."
    client = fake_evaluation_client(question, answer, 8)
    with patch("interview.Groq", return_value=client):
        record = interview.evaluate_and_save(SESSION_ID, question, answer)
    if record["score"] != 8:
        raise TestFailure("Validated score was not returned")
    with interview.connect_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT score FROM answers
                WHERE session_id = %s AND question = %s AND answer = %s
                """,
                (SESSION_ID, question, answer),
            )
            row = cursor.fetchone()
    if row != (8,):
        raise TestFailure("The evaluated answer was not found in the database")
    return "validated score 8 and answer row were saved"


def test_unknown_answer_scores_zero() -> str:
    question = generated_questions[1]["question"]
    answer = "I do not know."
    client = fake_evaluation_client(question, answer, 0)
    with patch("interview.Groq", return_value=client):
        record = interview.evaluate_and_save(SESSION_ID, question, answer)
    if record["score"] != 0:
        raise TestFailure("Expected the rubric's zero score")
    with interview.connect_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT score FROM answers
                WHERE session_id = %s AND question = %s AND answer = %s
                """,
                (SESSION_ID, question, answer),
            )
            row = cursor.fetchone()
    if row != (0,):
        raise TestFailure("The zero-score answer was not found in the database")
    return "zero score was validated and saved"


def test_scorecard_computed() -> str:
    with patch("scorecard.Groq", FakeScorecardGroq):
        result = scorecard.build_scorecard(SESSION_ID, jd_text, resume_text)
    if result["interview_score"] != 40:
        raise TestFailure("Expected average score 4 multiplied by 10")
    if result["match_percent"] != 76 or len(result["per_question"]) != 2:
        raise TestFailure("Scorecard fields did not match saved test answers")
    return "scorecard returned score 40, match 76, and two answer rows"


def test_search_returns_relevant_chunk() -> str:
    results = store.search(jd_text[:1000], k=10)
    expected_source = JD_PATH.name
    if not any(result["source"] == expected_source for result in results):
        raise TestFailure("Evnek JD did not appear in the nearest results")
    return "cosine search returned a chunk from the Evnek JD"


def main() -> None:
    results = []
    try:
        indexed_count = store.index_jds()
        print(f"Setup: JD index ready ({indexed_count} chunks).")
        delete_test_rows()

        results.append(run_case("upload resume", test_upload_resume))
        results.append(run_case("generate questions", test_generate_questions))
        results.append(run_case("answer scored and saved", test_answer_scored_and_saved))
        results.append(run_case("I-do-not-know scored 0", test_unknown_answer_scores_zero))
        results.append(run_case("scorecard computed", test_scorecard_computed))
        results.append(run_case("search returns relevant chunk", test_search_returns_relevant_chunk))
    except Exception as error:
        print(f"FAIL: test setup — {type(error).__name__}")
        results.append(False)
    finally:
        try:
            delete_test_rows()
            print("Cleanup: deleted answers for session_id 'test'.")
        except Exception as error:
            print(f"FAIL: cleanup — {type(error).__name__}")
            results.append(False)

    if not results or not all(results):
        raise SystemExit(1)
    print("All 6 test cases passed.")


if __name__ == "__main__":
    main()
