from io import BytesIO
from uuid import uuid4

import streamlit as st

import ingest
import interview
import questions
import scorecard

st.set_page_config(page_title="AI Interviewer")
st.title("AI Interviewer")

defaults = {
    "page": "Start",
    "jd_text": "",
    "resume_text": "",
    "questions": [],
    "question_index": 0,
    "session_id": "",
    "scorecard": None,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

if st.session_state["page"] == "Start":
    st.header("Start")
    jd_text = st.text_area("Paste the job description", key="jd_input")
    resume_file = st.file_uploader("Upload your resume (PDF)", type=["pdf"])

    if st.button("Start Interview"):
        if not jd_text.strip():
            st.error("Please paste a job description.")
        elif resume_file is None:
            st.error("Please upload a PDF resume.")
        else:
            resume_text = ingest.read_resume(BytesIO(resume_file.getvalue()))
            with st.spinner("Preparing your interview questions..."):
                generated_questions = questions.generate_questions(
                    jd_text, resume_text, n=5
                )
            st.session_state["jd_text"] = jd_text
            st.session_state["resume_text"] = resume_text
            st.session_state["questions"] = generated_questions
            st.session_state["question_index"] = 0
            st.session_state["session_id"] = str(uuid4())
            st.session_state["scorecard"] = None
            st.session_state["page"] = "Interview"
            st.rerun()

elif st.session_state["page"] == "Interview":
    generated_questions = st.session_state["questions"]
    question_index = st.session_state["question_index"]
    total_questions = len(generated_questions)

    if question_index >= total_questions:
        st.session_state["page"] = "Scorecard"
        st.rerun()

    current_question = generated_questions[question_index]
    st.header("Interview")
    st.write(f"Question {question_index + 1} of {total_questions}")
    st.write(current_question["question"])
    st.caption(f"Skill: {current_question['skill']}")

    with st.form(f"answer_form_{question_index}"):
        candidate_answer = st.text_area("Your answer")
        submitted = st.form_submit_button("Submit")

    if submitted:
        if not candidate_answer.strip():
            st.error("Please enter an answer before submitting.")
        else:
            with st.spinner("Evaluating your answer..."):
                interview.evaluate_and_save(
                    st.session_state["session_id"],
                    current_question["question"],
                    candidate_answer,
                )
            st.session_state["question_index"] += 1
            if st.session_state["question_index"] >= total_questions:
                st.session_state["page"] = "Scorecard"
            st.rerun()

elif st.session_state["page"] == "Scorecard":
    st.header("Scorecard")
    if st.session_state["scorecard"] is None:
        with st.spinner("Building your scorecard..."):
            st.session_state["scorecard"] = scorecard.build_scorecard(
                st.session_state["session_id"],
                st.session_state["jd_text"],
                st.session_state["resume_text"],
            )

    result = st.session_state["scorecard"]
    score_column, match_column = st.columns(2)
    score_column.metric("Interview score", f"{result['interview_score']:.1f} / 100")
    match_column.metric("Job match", f"{result['match_percent']}%")

    st.subheader("Missing skills")
    for skill in result["missing_skills"]:
        st.markdown(f"- {skill}")

    st.info(result["project_line"])
    st.subheader("Answer feedback")
    st.dataframe(
        [
            {"question": row["question"], "score": row["score"], "gaps": row["gaps"]}
            for row in result["per_question"]
        ],
        hide_index=True,
        use_container_width=True,
    )
