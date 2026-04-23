from sqlalchemy import Column, Integer, String, DateTime, func, Text, Boolean
from app.database import Base


class Farmer(Base):
    __tablename__ = "farmers"

    id = Column(Integer, primary_key=True, index=True)
    phone_number = Column(String(20), index=True)  # Removed unique=True to allow multiple farmers per number
    name = Column(String(255), nullable=True)
    village = Column(String(255), nullable=True)
    district = Column(String(255), nullable=True)
    state = Column(String(255), nullable=True)
    land_in_acres = Column(String(100), nullable=True)
    crop_type = Column(String(255), nullable=True)
    problem = Column(Text, nullable=True)
    current_question_id = Column(Integer, default=0)
    confirmation = Column(Boolean, default=False)
    waiting_for_confirmation = Column(Boolean, default=False)
    rag_answer = Column(Text, nullable=True)
    conversation_state = Column(String(50), default="asking_questions")  # asks_problem, confirm_answer, ask_more, offer_expert, provide_number, end_call
    # New fields for question repetition
    last_question = Column(Text, nullable=True)  # Store the last question asked
    repeat_count = Column(Integer, default=0)  # Track how many times question has been repeated
    # New fields for interruption handling
    ai_speaking = Column(Boolean, default=False)  # Track if AI is currently speaking
    interrupted_response = Column(Text, nullable=True)  # Store AI response that was interrupted
    ai_response_position = Column(Integer, default=0)  # Track position in interrupted response
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
