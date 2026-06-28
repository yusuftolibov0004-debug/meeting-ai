from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base, Meeting
from datetime import datetime
import uuid
import json
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///meetingai.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)
    print("✅ Database tayyor!")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_meeting(db, title, audio_filename=None):
    meeting = Meeting(
        id=str(uuid.uuid4()),
        title=title,
        audio_filename=audio_filename,
        status="processing",
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return meeting

def update_meeting_transcript(db, meeting_id, transcript):
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if meeting:
        meeting.transcript = transcript
        meeting.status = "analyzing"
        db.commit()
        db.refresh(meeting)
    return meeting

def update_meeting_analysis(db, meeting_id, result: dict):
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if meeting:
        meeting.summary = result.get("summary", "")
        meeting.action_items = json.dumps(result.get("action_items", []))
        meeting.decisions = json.dumps(result.get("decisions", []))
        meeting.follow_up_email = result.get("follow_up_email", "")
        meeting.next_agenda = json.dumps(result.get("next_agenda", []))
        meeting.participants = json.dumps(result.get("participants", []))
        meeting.status = "completed"
        db.commit()
        db.refresh(meeting)
    return meeting

def get_all_meetings(db):
    return db.query(Meeting).order_by(Meeting.created_at.desc()).all()

def get_meeting_by_id(db, meeting_id):
    return db.query(Meeting).filter(Meeting.id == meeting_id).first()

def delete_meeting(db, meeting_id):
    meeting = get_meeting_by_id(db, meeting_id)
    if meeting:
        db.delete(meeting)
        db.commit()
    return meeting