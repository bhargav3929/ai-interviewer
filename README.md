# AI Interviewer

An AI-powered mock interview platform that analyzes a candidate's resume and target job description, conducts personalized interviews, evaluates answers, and generates a job-readiness scorecard using LLMs, RAG, and function calling.

## Modules

- Resume Parser: Extracts structured information from uploaded PDF resumes.
- Job Description Analyzer: Identifies required skills and qualifications.
- Embedding Module: Converts job description chunks into vector embeddings.
- RAG Retrieval Module: Retrieves relevant job requirements using pgvector similarity search.
- Question Generator: Generates personalized interview questions using Gemini.
- Interview Engine: Manages the question-by-question interview flow.
- Answer Evaluator: Scores answers using a consistent evaluation rubric.
- Function Calling Module: Converts evaluation results into structured function arguments.
- Database Module: Stores interview questions, answers, scores, and skill gaps.
- Scorecard Module: Calculates and displays interview performance and job-readiness insights.

## Tech stack

| Layer | Technology |
| --- | --- |
| Programming Language | Python |
| Backend API | FastAPI |
| Frontend / UI | Streamlit |
| LLM | Google Gemini API (free tier) |
| Embeddings | Gemini Embedding API (free tier, subject to availability) |
| AI Integration | Gemini Function Calling |
| RAG Framework | Direct Python implementation |
| Vector Database | Neon PostgreSQL + pgvector |
| PDF Parsing | pypdf |
| Database Access | psycopg (plain SQL) |
| Data Validation | Pydantic |
| Code Repository | GitHub |
| Deployment | Streamlit Community Cloud |
