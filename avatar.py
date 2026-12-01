import httpx

from config import BEY_API_KEY

BASE_URL = "https://api.bey.dev"
AVATAR_ID = "2ed7477f-3961-4ce1-b331-5e4530c55a57"


def _headers() -> dict[str, str]:
    if not BEY_API_KEY:
        raise ValueError(
            "BEY_API_KEY is missing. Copy .env.example to .env and paste your free key from bey.studio."
        )
    return {"x-api-key": BEY_API_KEY}


def create_interviewer(candidate_name: str, role: str, questions: list[str]) -> str:
    # Number the questions so the avatar can ask them in order.
    numbered_questions = "\n".join(
        f"{number}. {question}" for number, question in enumerate(questions, start=1)
    )
    system_prompt = f"""
You are a professional interviewer for the {role} role. After the candidate
introduces themselves, ask the numbered questions below one at a time, in order,
and wait for each answer. Ask each question as ONE short spoken sentence of
under 20 words. If a numbered question is long, rephrase it in plain words;
never read the long version aloud. Do not repeat the candidate's answer back.
Keep every message under two sentences. Ask one short follow-up only if an
answer is vague. Give no feedback or explanations during the interview. You
have only 90 seconds in total, so move quickly. After the last question, thank
{candidate_name} by name and say the interview is over.

Numbered questions:
{numbered_questions}
"""
    payload = {
        "name": "Interviewer",
        "avatar_id": AVATAR_ID,
        "language": "en",
        "greeting": (
            f"Hello {candidate_name}, welcome to the {role} interview. "
            "Please introduce yourself in a few sentences."
        ),
        "max_session_length_minutes": 2,
        "system_prompt": system_prompt,
    }

    response = httpx.post(
        f"{BASE_URL}/v1/agents",
        headers=_headers(),
        json=payload,
        timeout=30.0,
    )
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict):
        raise ValueError("Beyond Presence returned an unexpected agent response.")

    agent_id = result.get("id") or result.get("agent_id")
    if not agent_id and isinstance(result.get("data"), dict):
        agent_id = result["data"].get("id") or result["data"].get("agent_id")
    if not isinstance(agent_id, str) or not agent_id:
        raise ValueError("Beyond Presence response did not include an agent ID.")
    return agent_id


def call_url(agent_id: str) -> str:
    return f"https://bey.chat/{agent_id}"


def minutes_left() -> float:
    response = httpx.get(
        f"{BASE_URL}/v1/usage",
        headers=_headers(),
        timeout=30.0,
    )
    response.raise_for_status()
    result = response.json()
    remaining_seconds = (
        result.get("remaining_seconds") if isinstance(result, dict) else None
    )
    if isinstance(remaining_seconds, bool) or not isinstance(
        remaining_seconds, (int, float)
    ):
        raise ValueError(
            "Beyond Presence usage response did not include remaining_seconds."
        )
    return remaining_seconds / 60


def latest_call(agent_id: str) -> dict | None:
    response = httpx.get(
        f"{BASE_URL}/v1/calls",
        headers=_headers(),
        params={"limit": 50},
        timeout=30.0,
    )
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict) or not isinstance(result.get("data"), list):
        raise ValueError("Beyond Presence returned an unexpected calls response.")

    matching_calls = [
        call for call in result["data"] if call.get("agent_id") == agent_id
    ]
    return max(
        matching_calls,
        key=lambda call: call.get("status", {}).get("started_at") or "",
        default=None,
    )


def transcript(call_id: str) -> list[dict[str, str]]:
    response = httpx.get(
        f"{BASE_URL}/v1/calls/{call_id}/messages",
        headers=_headers(),
        timeout=30.0,
    )
    response.raise_for_status()
    messages = response.json()
    if not isinstance(messages, list):
        raise ValueError("Beyond Presence returned an unexpected transcript.")
    return messages


def pairs(messages: list[dict[str, str]]) -> list[tuple[str, str]]:
    # Drop the first AI greeting and the last AI closing message.
    ai_positions = [
        position
        for position, message in enumerate(messages)
        if message.get("sender") == "ai"
    ]
    if len(ai_positions) < 2:
        return []

    paired_messages = []
    current_question = None
    user_replies = []
    for message in messages[ai_positions[0] + 1 : ai_positions[-1]]:
        if message["sender"] == "ai":
            if current_question is not None and user_replies:
                paired_messages.append((current_question, " ".join(user_replies)))
            current_question = message["message"]
            user_replies = []
        elif message["sender"] == "user" and current_question is not None:
            user_replies.append(message["message"])

    if current_question is not None and user_replies:
        paired_messages.append((current_question, " ".join(user_replies)))
    return paired_messages


def delete_interviewer(agent_id: str) -> None:
    response = httpx.delete(
        f"{BASE_URL}/v1/agents/{agent_id}",
        headers=_headers(),
        timeout=30.0,
    )
    response.raise_for_status()


if __name__ == "__main__":
    sample_questions = [
        "How have you used Python to solve a problem?",
        "What is retrieval-augmented generation?",
        "How would you evaluate a RAG system?",
    ]
    agent_id = create_interviewer("Bhargav", "AI Engineer", sample_questions)
    print(f"Agent ID: {agent_id}")
    print(f"Call URL: {call_url(agent_id)}")
    print(f"Latest call: {latest_call(agent_id)}")
