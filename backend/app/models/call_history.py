from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from app.database import Base


class CallHistory(Base):
    __tablename__ = "call_history"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), index=True)
    call_sid = Column(String(255), unique=True, index=True)
    date = Column(DateTime, default=func.now())
    started_at = Column(DateTime, default=func.now())
    ended_at = Column(DateTime, nullable=True)
