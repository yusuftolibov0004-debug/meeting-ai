from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Form
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from dotenv import load_dotenv
import uvicorn
import json
import os
import shutil
import uuid

load_dotenv()

from database import (
    init_db, get_db,
    create_meeting, update_meeting_transcript,
    update_meeting_analysis, get_all_meetings,
    get_meeting_by_id, delete_meeting
)
from ai import (
    transcribe_audio, analyze_meeting,
    analyze_transcript_text, generate_questions,
    chat_about_meeting
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    print("🚀 MeetingAI API ishga tushdi!")
    yield

app = FastAPI(title="MeetingAI API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TranscriptRequest(BaseModel):
    title: str
    transcript: str

class ChatRequest(BaseModel):
    message: str
    chat_history: Optional[list] = []

@app.get("/")
async def root():
    return {"message": "MeetingAI API ishlayapti!", "status": "ok"}

@app.post("/meetings/upload-audio")
async def upload_audio(
    title: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    allowed_types = [
        "audio/mpeg", "audio/mp3", "audio/wav",
        "audio/mp4", "audio/m4a", "audio/ogg",
        "audio/webm", "video/mp4", "video/webm"
    ]

    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Faqat audio fayllar! ({file.content_type})"
        )

    file_id = str(uuid.uuid4())
    file_extension = file.filename.split(".")[-1]
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.{file_extension}")

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    meeting = create_meeting(db, title=title, audio_filename=file.filename)

    try:
        transcript = transcribe_audio(file_path)
        update_meeting_transcript(db, meeting.id, transcript)

        analysis = analyze_meeting(transcript, title)
        updated = update_meeting_analysis(db, meeting.id, analysis)

        return {
            "id": updated.id,
            "title": updated.title,
            "status": "completed",
            "summary": updated.summary,
            "action_items": json.loads(updated.action_items or "[]"),
            "decisions": json.loads(updated.decisions or "[]"),
            "participants": json.loads(updated.participants or "[]"),
            "key_topics": analysis.get("key_topics", []),
            "sentiment": analysis.get("sentiment", "neutral"),
            "meeting_effectiveness": analysis.get("meeting_effectiveness", "medium"),
            "message": "Yigʻilish muvaffaqiyatli tahlil qilindi!"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/meetings/upload-transcript")
async def upload_transcript(
    request: TranscriptRequest,
    db: Session = Depends(get_db)
):
    meeting = create_meeting(db, title=request.title)
    update_meeting_transcript(db, meeting.id, request.transcript)

    try:
        analysis = analyze_transcript_text(request.transcript, request.title)
        updated = update_meeting_analysis(db, meeting.id, analysis)

        return {
            "id": updated.id,
            "title": updated.title,
            "status": "completed",
            "summary": updated.summary,
            "action_items": json.loads(updated.action_items or "[]"),
            "decisions": json.loads(updated.decisions or "[]"),
            "participants": json.loads(updated.participants or "[]"),
            "key_topics": analysis.get("key_topics", []),
            "sentiment": analysis.get("sentiment", "neutral"),
            "meeting_effectiveness": analysis.get("meeting_effectiveness", "medium"),
            "follow_up_email": updated.follow_up_email,
            "next_agenda": json.loads(updated.next_agenda or "[]"),
            "message": "Yigʻilish muvaffaqiyatli tahlil qilindi!"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/meetings")
async def list_meetings(db: Session = Depends(get_db)):
    meetings = get_all_meetings(db)
    return {
        "meetings": [
            {
                "id": m.id,
                "title": m.title,
                "status": m.status,
                "audio_filename": m.audio_filename,
                "created_at": m.created_at.isoformat(),
            }
            for m in meetings
        ]
    }

@app.get("/meetings/{meeting_id}")
async def get_meeting(meeting_id: str, db: Session = Depends(get_db)):
    meeting = get_meeting_by_id(db, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting topilmadi!")

    analysis = {}
    if meeting.status == "completed":
        analysis = {
            "summary": meeting.summary,
            "action_items": json.loads(meeting.action_items or "[]"),
            "decisions": json.loads(meeting.decisions or "[]"),
            "participants": json.loads(meeting.participants or "[]"),
            "follow_up_email": meeting.follow_up_email,
            "next_agenda": json.loads(meeting.next_agenda or "[]"),
        }

    return {
        "id": meeting.id,
        "title": meeting.title,
        "transcript": meeting.transcript,
        "audio_filename": meeting.audio_filename,
        "status": meeting.status,
        "created_at": meeting.created_at.isoformat(),
        **analysis
    }

@app.delete("/meetings/{meeting_id}")
async def remove_meeting(meeting_id: str, db: Session = Depends(get_db)):
    meeting = delete_meeting(db, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting topilmadi!")
    return {"message": "Meeting ochirildi!"}

@app.post("/meetings/{meeting_id}/questions")
async def get_questions(meeting_id: str, db: Session = Depends(get_db)):
    meeting = get_meeting_by_id(db, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting topilmadi!")

    questions = generate_questions(meeting.transcript or "")
    return {"questions": questions}

@app.post("/meetings/{meeting_id}/chat")
async def chat_endpoint(
    meeting_id: str,
    request: ChatRequest,
    db: Session = Depends(get_db)
):
    meeting = get_meeting_by_id(db, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting topilmadi!")

    analysis = {
        "summary": meeting.summary or "",
        "action_items": json.loads(meeting.action_items or "[]"),
        "decisions": json.loads(meeting.decisions or "[]"),
        "key_topics": [],
    }

    response = chat_about_meeting(
        transcript=meeting.transcript or "",
        analysis=analysis,
        chat_history=request.chat_history,
        user_message=request.message,
    )

    return {"response": response, "meeting_id": meeting_id}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)