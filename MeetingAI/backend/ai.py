import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def transcribe_audio(file_path: str) -> str:
    with open(file_path, "rb") as audio_file:
        transcription = client.audio.transcriptions.create(
            file=(os.path.basename(file_path), audio_file.read()),
            model="whisper-large-v3",
            response_format="text",
            language="en",
        )
    return transcription

def analyze_meeting(transcript: str, title: str) -> dict:
    prompt = f"""You are an expert meeting analyst. Analyze this meeting transcript and extract key information.

Meeting Title: {title}

Transcript:
{transcript[:4000]}

Respond with ONLY valid JSON, no markdown, no extra text:
{{
    "summary": "<3-4 sentence comprehensive summary of the meeting>",
    "participants": ["<participant 1>", "<participant 2>"],
    "action_items": [
        {{
            "task": "<what needs to be done>",
            "owner": "<who is responsible>",
            "deadline": "<deadline if mentioned, else 'Not specified'>"
        }}
    ],
    "decisions": [
        "<decision 1>",
        "<decision 2>"
    ],
    "key_topics": ["<topic 1>", "<topic 2>", "<topic 3>"],
    "follow_up_email": "<professional follow-up email text summarizing the meeting, action items and next steps>",
    "next_agenda": [
        "<agenda item 1 for next meeting>",
        "<agenda item 2 for next meeting>"
    ],
    "sentiment": "<positive/neutral/negative>",
    "meeting_effectiveness": "<high/medium/low>"
}}"""

    response = client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": "You are an expert meeting analyst. Always respond with valid JSON only. No markdown backticks."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        model="llama-3.1-8b-instant",
        temperature=0.1,
        max_tokens=2048,
    )

    raw = response.choices[0].message.content.strip()
    raw = raw.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {
            "summary": raw[:500],
            "participants": [],
            "action_items": [],
            "decisions": [],
            "key_topics": [],
            "follow_up_email": "",
            "next_agenda": [],
            "sentiment": "neutral",
            "meeting_effectiveness": "medium"
        }

def analyze_transcript_text(transcript: str, title: str) -> dict:
    return analyze_meeting(transcript, title)

def generate_questions(transcript: str) -> list:
    prompt = f"""Based on this meeting transcript, generate 5 insightful follow-up questions.

Transcript:
{transcript[:2000]}

Respond with ONLY a JSON array of questions:
["<question 1>", "<question 2>", "<question 3>", "<question 4>", "<question 5>"]"""

    response = client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": "You are a meeting expert. Respond with valid JSON array only."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        model="llama-3.1-8b-instant",
        temperature=0.3,
        max_tokens=512,
    )

    raw = response.choices[0].message.content.strip()
    raw = raw.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(raw)
    except:
        return [
            "What were the main decisions made?",
            "Who is responsible for the action items?",
            "What are the next steps?",
            "Were all agenda items covered?",
            "What blockers were identified?"
        ]

def chat_about_meeting(
    transcript: str,
    analysis: dict,
    chat_history: list,
    user_message: str
) -> str:
    messages = [
        {
            "role": "system",
            "content": f"""You are an AI assistant that has analyzed a meeting and can answer questions about it.

Meeting Summary: {analysis.get('summary', '')}

Key Topics: {', '.join(analysis.get('key_topics', []))}

Action Items: {json.dumps(analysis.get('action_items', []))}

Decisions: {json.dumps(analysis.get('decisions', []))}

Full Transcript (excerpt):
{transcript[:2000]}

Answer questions about this meeting clearly and concisely."""
        }
    ]

    for msg in chat_history[-8:]:
        messages.append({
            "role": msg["role"],
            "content": msg["content"]
        })

    messages.append({
        "role": "user",
        "content": user_message
    })

    response = client.chat.completions.create(
        messages=messages,
        model="llama-3.1-8b-instant",
        temperature=0.3,
        max_tokens=1024,
    )

    return response.choices[0].message.content