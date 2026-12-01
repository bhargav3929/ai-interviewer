from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="AI Interviewer")


class QuestionRequest(BaseModel):
    jd: str
    resume: str


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/questions")
def questions(request: QuestionRequest):
    jd_excerpt = request.jd[:60]
    return {
        "questions": [
            f"What experience do you have with {jd_excerpt}?",
            f"How would you approach work involving {jd_excerpt}?",
            f"How would you demonstrate your skills in {jd_excerpt}?",
        ]
    }
