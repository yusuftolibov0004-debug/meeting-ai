from sqlalchemy import Column, String, Text, DateTime, Float
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import uuid

Base = declarative_base()

class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String, nullable=False)
    transcript = Column(Text, nullable=True)
    audio_filename = Column(String, nullable=True)
    duration = Column(Float, default=0.0)
    summary = Column(Text, nullable=True)
    action_items = Column(Text, nullable=True)
    decisions = Column(Text, nullable=True)
    follow_up_email = Column(Text, nullable=True)
    next_agenda = Column(Text, nullable=True)
    participants = Column(Text, nullable=True)
    status = Column(String, default="processing")
    created_at = Column(DateTime, default=datetime.now)