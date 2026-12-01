# Viva Questions and Answers

### 1. What is RAG, and why not just use ChatGPT?

I use retrieval-augmented generation to find relevant job-description chunks before asking the model for interview questions. This gives the prompt job-specific context instead of relying only on general model knowledge. I still use a Groq-hosted model to generate the response.

### 2. Why did I not fine-tune a model?

I did not fine-tune a model because this project can provide job and resume context in each prompt. Fine-tuning would need training data and more setup, while the current code uses API calls and local retrieval. I can update the job-description files without training a model again.

### 3. What is an embedding?

I use an embedding as a list of numbers that represents text. FastEmbed creates 384-dimensional vectors for job-description chunks and search queries. Similar text should have vectors that are near each other in the vector search.

### 4. How does similarity search work?

I embed the search text with the same local model used for the stored chunks. PostgreSQL orders the vectors using the cosine-distance operator `<=>`. The `search()` function returns the nearest `k` chunks first.

### 5. Why did I choose PostgreSQL with pgvector?

I can store ordinary interview answers and vectorized job-description chunks in PostgreSQL. pgvector lets my SQL query order chunks by vector distance, and psycopg keeps database access in plain SQL. The project is set up to use Neon PostgreSQL.

### 6. What is a chunk, and why is it 600 characters?

I split job-description text into chunks of 600 characters with a 100-character overlap. The overlap keeps a little surrounding context when text crosses a chunk boundary. This is a simple character-based choice in `ingest.chunk()`, not semantic or token-based chunking.

### 7. What happens if the answer or skill is not in the JD bank?

I search only the job descriptions stored in the local `data/jds/` folder and their database chunks. If the table is empty, the app cannot find chunks and shows an error; if it is nonempty, search returns the nearest chunks even when they may not be a good match. My app does not search the web or guarantee that every required skill is in the bank.

### 8. How do I reduce hallucination?

I give the question generator the job description, retrieved chunks, and resume, and ask it to tie each question to a named job skill. I validate the JSON shape and use a fixed scoring rubric for answers. These checks reduce some errors, but they cannot guarantee that the model is always correct.

### 9. What is function calling, and why does the model not write to the database?

I ask Groq to return the question, answer, score, and gaps through a named function-call format. My Python code checks the fields and score range before inserting the row with psycopg. The model returns structured data; only my application code performs the database write.

### 10. What does the project cost?

I chose open-source Python packages and the README targets free plans for Groq, Beyond Presence, Neon, and Streamlit Community Cloud. The README does not state a fixed price or monthly quota, so I do not promise a specific dollar cost or no-card eligibility. My app reads the avatar's remaining minutes and warns below two minutes.

### 11. Where is the project deployed, and what happens when it sleeps?

I deploy the Streamlit app on Streamlit Community Cloud, as described in the README. If the hosting platform suspends an inactive app, a visitor may need to wait for it to start again; the code has no background worker. When the process starts, my cached indexing check runs and skips reindexing if the JD table already has rows.

### 12. How do I keep API keys safe?

I keep local values in `.env`, which is listed in `.gitignore`, and use Streamlit Secrets when the app runs on the hosted platform. `config.py` reads secrets only in an active Streamlit context and otherwise uses local environment values. I do not put key values in the source files or commit the real secrets file.

### 13. How would I scale this project?

I would first measure database latency, embedding time, and model response time under real use. Then I could add authentication, request limits, database connection pooling, and a managed background job for indexing. I would also review privacy, monitoring, and provider quotas before supporting more users.

### 14. What did I learn from building it?

I learned how to extract PDF text, split documents, create embeddings, and retrieve relevant chunks from PostgreSQL. I also practiced calling an LLM, validating structured responses, and storing records with plain SQL. I learned that an AI score needs clear limits and should not be treated as a guaranteed judgment.

### 15. How could this be used in industry?

I could use this design as a practice tool that combines a person's resume with role-specific requirements. A company could adapt retrieval and answer review for internal learning or interview preparation. I would keep a human in the decision process and review privacy, fairness, and model quality before using it with applicants.
