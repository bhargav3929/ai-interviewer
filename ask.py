import sys

from groq import Groq

from config import GROQ_API_KEY

# Read the question given after the script name.
question = " ".join(sys.argv[1:])

# Send it to Groq and print the model's reply.
client = Groq(api_key=GROQ_API_KEY)
response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[{"role": "user", "content": question}],
)
print(response.choices[0].message.content)
