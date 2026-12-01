# AI Interviewer — Project Report

## 1. Abstract

AI Interviewer is a Python application for practicing interviews. A candidate enters a name and role in a Streamlit chat and uploads a PDF resume. The application extracts its text, retrieves job-description chunks from PostgreSQL with pgvector, and asks Groq to create personalized interview questions linked to the job and candidate. The candidate can answer in a text interview or use a Beyond Presence avatar call. Answers are sent to Groq for a rubric-based score and skill-gap summary; the response is validated and stored in PostgreSQL. The scorecard calculates an interview score and asks Groq to compare the resume with the retrieved job description. It displays missing skills, answer feedback, and a labelled project idea. Local FastEmbed embeddings support retrieval.

## 2. Problem Statement

Generic interview practice does not necessarily reflect a particular job or a candidate's resume. Candidates also need a way to practice answers and review areas that may need improvement. This project uses resume text and retrieved job-description content to create practice questions, collect answers, and present model-generated feedback. Its scores and job-match estimate are practice aids, not hiring decisions or guaranteed predictions.

## 3. Objectives

- Extract text from an uploaded PDF resume.
- Store job-description chunks and retrieve similar chunks using local embeddings and pgvector.
- Generate role- and candidate-specific interview questions through Groq.
- Support typed answers and an optional Beyond Presence avatar interview, then validate and save answer evaluations.
- Present an interview score, a separate resume-to-job match estimate, missing skills, and a project idea.

## 4. System Architecture

```text
                         +-----------------------------+
                         | Candidate                   |
                         +--------------+--------------+
                                        |
                                        v
                         +-----------------------------+
                         | Streamlit UI (app.py)       |
                         | Start / Interview / Scorecard|
                         +--------------+--------------+
                                        |
                  +---------------------+---------------------+
                  |                     |                     |
                  v                     v                     v
        +-------------------+  +-------------------+  +-------------------+
        | questions.py      |  | interview.py      |  | scorecard.py      |
        | generate_questions|  | evaluate_and_save |  | build_scorecard   |
        +---------+---------+  +----+----------+---+  +----+----------+---+
                  |                 |          |          |          |
                  |                 |          |          |          |
                  +-----------------+----------+----------+          |
                                    |                                |
                                    v                                v
                           +-------------------+            +------------------+
                           | Groq API          |            | PostgreSQL       |
                           | gpt-oss-120b      |            | answers table    |
                           +-------------------+            +------------------+
                                    ^
                                    |
                +-------------------+-------------------+
                |                                       |
                v                                       v
        +-------------------+                  +----------------------+
        | FastEmbed         |                  | PostgreSQL + pgvector|
        | local BGE model   +----------------->| jd_chunks table      |
        +-------------------+                  +----------------------+

        Video mode: Streamlit iframe <----> Beyond Presence call page/API
        Separate prototype: main.py FastAPI endpoints (not called by app.py)
```

For an interview, the candidate provides a name, role, and PDF resume in the Streamlit app. The app extracts resume text and searches stored job-description chunks for the role. The question module uses that context and the resume to request questions from Groq. Text mode presents five questions one at a time; video mode creates an avatar call with three questions. Answers are evaluated through Groq function calling, checked by Python, and inserted into PostgreSQL. The scorecard reads saved answers, calculates the average score on a 0–100 scale, and separately asks Groq to compare the job description with the resume. The app.py flow calls Python modules directly; the separate FastAPI prototype is not part of this flow.

## 5. Modules

**`ingest.py`** — `load_jds()` reads sorted `.txt` files from `data/jds/` and returns their filenames and text. `read_resume(path)` extracts text from every page of a PDF. `chunk(text, size=600, overlap=100)` splits text into overlapping character chunks and validates its size and overlap arguments.

**`store.py`** — `embed_texts(texts)` uses the local `BAAI/bge-small-en-v1.5` FastEmbed model to produce 384-dimensional embeddings. `connect_db()` registers pgvector and creates `jd_chunks` if needed. `index_jds()` inserts chunks only when that table is empty, with a lock and second count check to avoid duplicate inserts during concurrent starts. `search(query, k=3)` embeds a query and returns the nearest chunks ordered by cosine distance.

**`questions.py`** — `generate_questions(jd_text, resume_text, n=8)` retrieves up to four stored chunks, sends the job description, retrieved context, and resume to Groq, and parses the response as a JSON list. It checks the requested question count and that each item contains string `question` and `skill` fields. The Streamlit app requests five questions for text mode and three for video mode.

**`interview.py`** — `connect_db()` creates the `answers` table if needed. `evaluate_and_save(session_id, question, answer)` asks Groq to return a forced `save_interview_answer` function call, validates its fields and 0–10 integer score, then inserts the record with Python and psycopg. The model does not write to the database directly.

**`scorecard.py`** — `build_scorecard(session_id, jd_text, resume_text)` reads the session's saved answers, checks stored scores, and calculates the average score multiplied by ten. It asks Groq to assess resume-to-job match separately from interview answers and return a match percentage, missing skills, and a project idea labelled as something to build.

**`app.py`** — `ensure_jds_are_indexed()` calls `store.index_jds()` and is cached with `st.cache_resource`. The Streamlit UI collects the candidate's name, role, and PDF; supports text and avatar interview modes; evaluates answers; and displays scorecard results and, for video mode, the transcript. The video mode checks Beyond Presence minutes when possible and falls back to text mode when fewer than two minutes remain.

**Other Python files** — `avatar.py` provides `create_interviewer()`, `call_url()`, `minutes_left()`, `latest_call()`, `transcript()`, `pairs()`, and `delete_interviewer()` for Beyond Presence calls. `config.py` loads local `.env` values, reads Streamlit secrets in a Streamlit context, and exposes `GEMINI_API_KEY`, which is not currently used by another module. `ask.py` sends a command-line question to Groq. `main.py` exposes FastAPI `health()` and `questions()` endpoints; its `/questions` endpoint returns three placeholder questions based on the first 60 characters of the JD and does not use the submitted resume.

## 6. Tech Stack

The project targets free-use services and open-source packages as specified in the PRD. Package choices support the implemented UI, API prototype, model calls, PDF parsing, local embeddings, and PostgreSQL storage.

| Package | Pinned version | Use in this project |
|---|---:|---|
| FastAPI | 0.165.0 | Provides the separate REST API prototype in `main.py`. |
| Uvicorn `[standard]` | 0.55.0 | ASGI server for running the FastAPI prototype. |
| Streamlit | 1.67.0 | Builds the browser-based chat, interview, and scorecard UI. |
| Groq | 1.7.0 | Calls the `openai/gpt-oss-120b` model for questions, answer evaluation, and scorecard fields. |
| Google GenAI | 3.6.1 | Included in requirements, but no current Python module imports or calls it. |
| psycopg `[binary]` | 3.3.9 | Connects to PostgreSQL and runs plain SQL. |
| pgvector | 0.5.1 | Adapts vectors for psycopg and supports vector similarity search. |
| pypdf | 7.2.0 | Extracts text from uploaded PDF resumes. |
| python-dotenv | 1.2.4 | Loads local settings from `.env`. |
| httpx | 0.29.0 | Calls the Beyond Presence HTTP API. |
| fastembed | 0.9.1 | Runs the BGE embedding model locally for job-description search. |

These are the versions pinned in `requirements.txt`; the file does not pin a Python runtime version. The Python packages are installable dependencies, while Groq, Beyond Presence, Neon, and Streamlit Community Cloud are external services with their own plan terms. The project is intended to use free tiers and avoid paid services, but quotas, card requirements, and eligibility can change and must be checked with each provider.

## 7. Database Design

The code creates two tables using plain SQL. There is no separate session table or foreign-key relationship between these tables.

**`jd_chunks`**

| Column | Type | Purpose |
|---|---|---|
| `id` | `serial primary key` | Row identifier. |
| `source` | `text` | Source job-description filename. |
| `chunk` | `text` | Stored job-description text chunk. |
| `embedding` | `vector(384)` | FastEmbed vector used for similarity search. |

**`answers`**

| Column | Type | Purpose |
|---|---|---|
| `id` | `serial primary key` | Row identifier. |
| `session_id` | `text` | Identifier assigned to the interview in Streamlit state. |
| `question` | `text` | Interview question. |
| `answer` | `text` | Candidate answer. |
| `score` | `int` | Validated answer score from 0 to 10. |
| `gaps` | `text` | Missing concepts returned by the evaluation. |
| `created_at` | `timestamptz default now()` | Row creation time. |

## 8. Test Cases

| Test case | Input | Expected result | Actual |
|---|---|---|---|
| Upload resume | A PDF uploaded on the Start page. | `read_resume()` extracts text for question generation. | see tests.py |
| Generate questions | Retrieved JD text and resume text. | Groq returns the requested number of question/skill objects; the code validates the JSON shape. | see tests.py |
| Answer scored and saved | A submitted question and candidate answer. | A validated 0–10 score and gaps are inserted into `answers`. | see tests.py |
| I-do-not-know scored 0 | The answer is `I do not know.` | The rubric instructs the model to score no answer as 0; Python validates the returned score but does not force it to 0. | see tests.py |
| Scorecard computed | A session ID with saved answers, JD text, and resume text. | The score is average answer score × 10; Groq supplies the separate match fields. | see tests.py |
| Search returns relevant chunk | A search query and indexed JD chunks. | `search()` returns up to `k` chunks ordered by cosine distance. | see tests.py |

**Testing note:** `tests.py` runs these six cases through the real local modules and database paths, using mocked Groq responses so test data is not sent to an external model. Each run prints PASS or FAIL; the Actual column points to the script rather than recording a run-specific result.

## 9. Limitations

- Groq, Beyond Presence, Neon, and hosting have free-tier quotas or resource limits. The avatar integration checks remaining minutes, but other provider limits can still prevent requests.
- Generated questions, scores, skill gaps, and match percentages depend on model responses and may vary. The scorecard is not a validated hiring assessment.
- The prompts and avatar are configured in English; multilingual interviews are not implemented.
- Resume text is not stored in the database tables, while job-description chunks are stored in `jd_chunks`. Resume and job text are sent to Groq for generation or evaluation; the app does not provide a privacy or retention management interface.
- Job descriptions are loaded from local `.txt` files in `data/jds/`; the Streamlit Start page asks for a role and resume rather than accepting a pasted JD.

## 10. Future Scope

- Add a native voice input or speech-to-text path beyond the hosted Beyond Presence call experience.
- Add a UI for browsing past interview sessions and their saved answers.
- Evaluate a Gemini embedding implementation as an alternative to the current local FastEmbed model.

## 11. References

- Streamlit documentation: <https://docs.streamlit.io/>
- FastAPI documentation: <https://fastapi.tiangolo.com/>
- Groq API documentation: <https://console.groq.com/docs>
- FastEmbed documentation: <https://qdrant.github.io/fastembed/>
- pgvector documentation: <https://github.com/pgvector/pgvector>
- Neon documentation: <https://neon.tech/docs>
