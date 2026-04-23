from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func, Text
from app.database import Base

class ChatHistory(Base):
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), index=True)
    call_id = Column(Integer, ForeignKey("call_history.id", ondelete="CASCADE"), index=True, nullable=True)
    call_sid = Column(String(255), index=True)
    sender = Column(String(50))
    message_text = Column(Text)            # ✅ FIXED HERE
    message_type = Column(String(50))
    timestamp = Column(DateTime, default=func.now())
