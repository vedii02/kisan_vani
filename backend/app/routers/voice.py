from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
from datetime import datetime
from enum import Enum
import os, json, logging, asyncio
import xml.sax.saxutils as saxutils
from concurrent.futures import TimeoutError

from app.database import get_db
from app.models import Farmer, CallHistory, ChatHistory
from app.services.farmer_response_handler import (
    handle_answer_confirmation,
    handle_ask_more_question,
    handle_expert_offer,
    handle_after_expert_number,
    process_rag_answer,
)

# Setup logging
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["voice"])

# ============== CONFIGURATION ==============
BASE_URL = os.getenv("BASE_URL", "").rstrip("/")

# Load questions configuration
config_path = os.path.join(os.path.dirname(__file__), "..", "config", "questions.json")
with open(config_path, "r", encoding="utf-8") as f:
    QUESTIONS = json.load(f)

# Speech recognition settings
MIN_SPEECH_LENGTH = 1  # Accept even very short speech (single character)
MAX_SPEECH_LENGTH = 1000  # Maximum characters to prevent abuse
MIN_CONFIDENCE = 0.1  # Lowered threshold for slow speakers (was 0.3)
MAX_REPEATS = 3  # Reasonable limit to prevent infinite loops
MAX_CALL_DURATION = 1800  # 30 minutes maximum call duration (seconds)
MAX_PROBLEM_ATTEMPTS = 5  # Maximum attempts for problem question before expert offer
MAX_TOTAL_ATTEMPTS = 10  # Maximum total attempts per call

# Allowed fields for security
ALLOWED_FARMER_FIELDS = {
    'name', 'village', 'crop_type', 'problem', 'land_in_acres', 
    'phone_number', 'district', 'state'
}


# ============== ENUMS ==============
class ConversationState(str, Enum):
    ASKING_QUESTIONS = "asking_questions"
    CONFIRM_ANSWER = "confirm_answer"
    ASK_MORE = "ask_more"
    OFFER_EXPERT = "offer_expert"
    PROVIDE_NUMBER = "provide_number"
    ASK_PROBLEM = "ask_problem"
    NO_INFO = "no_info"
    END_CALL = "end_call"


# ============== HELPER FUNCTIONS ==============

def fix_hindi_encoding(text):
    """
    Fix Hindi Unicode encoding issues from Twilio speech recognition
    Twilio sometimes sends Hindi text with incorrect encoding that needs to be normalized
    """
    if not text:
        return text
    
    try:
        # Check if this looks like double-encoded UTF-8 (common issue with Twilio)
        # Double-encoded UTF-8 often contains patterns like Ã Â¤ Â¥ etc.
        if 'Ã' in text or 'Â' in text or 'à¤' in text:
            try:
                # This is likely double-encoded UTF-8 that was interpreted as Latin-1
                # First, encode as Latin-1 to get the original bytes
                latin1_bytes = text.encode('latin-1')
                # Then decode as UTF-8 to get the correct text
                fixed = latin1_bytes.decode('utf-8')
                logger.info(f"Fixed double-encoded UTF-8: {text[:50]} -> {fixed[:50]}")
                return fixed
            except (UnicodeEncodeError, UnicodeDecodeError):
                pass
        
        # Try another approach: normalize and check for common patterns
        import unicodedata
        normalized = unicodedata.normalize('NFC', text)
        
        # If still contains garbled characters, try more aggressive fixing
        if 'à¤' in normalized:
            # This is mangled Devanagari text
            try:
                # Try to fix by treating it as Latin-1 bytes
                fixed_bytes = normalized.encode('latin-1', errors='ignore')
                fixed = fixed_bytes.decode('utf-8', errors='ignore')
                if len(fixed) > 0 and any('\u0900' <= char <= '\u097F' for char in fixed):
                    logger.info(f"Fixed mangled Devanagari: {text[:50]} -> {fixed[:50]}")
                    return fixed
            except:
                pass
        
        # If no fixing worked, return the normalized version
        return normalized
        
    except Exception as e:
        logger.warning(f"Encoding fix failed: {str(e)}, returning original text")
        return text

def xml_escape(text):
    """Safely escape text for XML"""
    return saxutils.escape(str(text) if text else "")


def create_twiml_response(content):
    """Create TwiML response"""
    return Response(
        content=f'<?xml version="1.0" encoding="UTF-8"?><Response>{content}</Response>',
        media_type="application/xml"
    )


def check_call_duration(call, db):
    """Check if call has exceeded maximum duration and end if needed"""
    if call.started_at:
        duration = (datetime.utcnow() - call.started_at).total_seconds()
        if duration > MAX_CALL_DURATION:
            logger.warning(f"Call exceeded maximum duration: {duration}s > {MAX_CALL_DURATION}s")
            call.ended_at = datetime.utcnow()
            call.status = "duration_exceeded"
            db.commit()
            return True
    return False


def safe_db_commit(db, error_message="Database error occurred"):
    """Safely commit database transaction with rollback on error"""
    try:
        db.commit()
        return True
    except Exception as e:
        logger.error(f"Database commit failed: {str(e)}")
        db.rollback()
        return False


def create_non_interruptible_say(text, call_id=None):
    """
    Create a non-interruptible Say block
    If call_id is provided, creates a gather block with proper timeout
    If call_id is None, creates a simple Say block
    """
    if call_id:
        # Use gather block with reasonable timeout to continue conversation
        return create_twiml_response(
            f'<Gather input="speech" language="hi-IN" bargeIn="false" '
            f'timeout="8" speechTimeout="12" maxSpeechTime="30" '
            f'action="{BASE_URL}/voice/handle/{call_id}" method="POST">'
            f'<Say voice="Polly.Aditi" bargeIn="false">{xml_escape(text)}</Say>'
            f'</Gather>'
        )
    else:
        # For final messages where no response is expected
        return create_twiml_response(f'<Say voice="Polly.Aditi" bargeIn="false">{xml_escape(text)}</Say>')


def create_gather_block(
    text, 
    call_id, 
    timeout=6, 
    speech_timeout=12,
    max_speech_time=45,
    barge_in=False,  # ✅ DEFAULT: NO interruptions allowed
    language="hi-IN",
    farmer_id=None,
    call_sid=None,
    db=None,
    question_id=None
):
    """
    Create a <Gather> block with speech input
    
    Args:
        text: Text to speak to farmer
        call_id: Current call ID
        timeout: How long to wait for any input (set to 8 seconds as requested)
        speech_timeout: How long to wait for speech to finish after it starts (12 seconds for slow speech)
        max_speech_time: Maximum speech duration (45 seconds for longer answers)
        barge_in: If True, allows farmer to interrupt AI (DEFAULT: False)
        language: Speech recognition language
        farmer_id: Farmer ID for chat history (optional)
        call_sid: Call SID for chat history (optional)
        db: Database session for chat history (optional)
        question_id: Current question ID for timing customization (optional)
    """
    # Save AI question to chat history if parameters provided
    if farmer_id and call_sid and db:
        save_chat_message(db, farmer_id, call_id, call_sid, text, sender="ai", msg_type="question")
        # Also save the last question to farmer record for repetition logic
        farmer = db.get(Farmer, farmer_id)
        if farmer:
            farmer.last_question = text
            farmer.repeat_count = 0  # Reset repeat count for new question
            
            # Initialize total attempts if not exists
            if not hasattr(farmer, 'total_attempts'):
                farmer.total_attempts = 0
            
            # Store AI response for interruption handling
            # Only store for longer responses that might be interrupted
            if len(text) > 50:  # Only store responses longer than 50 characters
                store_ai_response_for_interruption(farmer, text, db)
            
            safe_db_commit(db, "Failed to update farmer question data")
    
    # Customize timing based on question ID
    # Question 6 (problem question) gets 30 seconds max with early continuation
    if question_id == 6:
        timeout = 30  # 30 seconds maximum for problem description
        max_speech_time = 30  # Allow up to 30 seconds of speech
        speech_timeout = 5  # Short timeout for early continuation when farmer stops speaking
    elif question_id is None:
        # For non-question prompts (confirmations, repetitions, etc.), use standard timing
        # Keep the passed timeout value or use default
        pass  # Use the parameters as passed
    else:
        timeout = 6  # 6 seconds for questions 0-5
        max_speech_time = 30  # 30 seconds max for regular answers
        speech_timeout = 12  # Standard timeout
    
    return create_twiml_response(
        f'<Gather input="speech" language="{language}" bargeIn="{str(barge_in).lower()}" '
        f'speechModel="phone_call" timeout="{timeout}" speechTimeout="{speech_timeout}" '
        f'maxSpeechTime="{max_speech_time}" '
        f'action="{BASE_URL}/voice/handle/{call_id}" method="POST" '
        f'hints="हाँ, नहीं, जी, ठीक है, समझ गया, मेरा नाम, मेरा गांव, कृपया, धन्यवाद">'  # Enhanced hints for slow speakers
        f'<Say voice="Polly.Aditi" bargeIn="{str(barge_in).lower()}">{xml_escape(text)}</Say>'
        f'</Gather>'
    )


def validate_speech_input(speech, confidence=None):
    """
    Enhanced speech input validation for farmers with patient noise handling
    
    Returns:
        tuple: (is_valid: bool, cleaned_speech: str, error_message: str)
    """
    if not speech:
        return False, "", "कोई आवाज़ नहीं सुनाई दी।"
    
    # ✅ FIX HINDI ENCODING - Apply encoding fix before validation
    speech = fix_hindi_encoding(speech)
    
    # Remove extra whitespace but keep the content
    cleaned = " ".join(speech.split())
    
    # ✅ VERY LENIENT LENGTH CHECK - Accept even single characters
    # Farmers might say "हाँ", "नहीं", "जी" etc.
    if len(cleaned) < 1:
        logger.warning(f"Speech too short: {len(cleaned)} chars")
        return False, "", "कृपया कुछ बोलें।"
    
    if len(cleaned) > MAX_SPEECH_LENGTH:
        logger.warning(f"Speech too long: {len(cleaned)} chars")
        cleaned = cleaned[:MAX_SPEECH_LENGTH]
    
    # ✅ EXTREMELY LENIENT CONFIDENCE CHECK - Accept most speech
    # Only reject if confidence is virtually nonexistent
    if confidence is not None:
        try:
            conf_value = float(confidence)
            # Accept almost everything - only reject extremely low confidence
            if conf_value < 0.05:  # Extremely low threshold
                logger.warning(f"Extremely low confidence: {conf_value}")
                # But still accept if it contains meaningful content
                if len(cleaned) > 1 and any(char.isalpha() for char in cleaned):
                    logger.info(f"Accepting very low confidence speech with content: {cleaned[:50]}")
                else:
                    return False, "", "कृपया थोड़ा स्पष्ट रूप से बोलें।"
        except (ValueError, TypeError):
            pass  # Confidence not available or invalid - accept anyway
    
    # ✅ IGNORE BACKGROUND NOISE - Accept all meaningful speech
    # Farmers are in fields with animals, vehicles, etc. - ignore it!
    # Only reject if it's ABSOLUTELY meaningless (pure noise)
    extreme_noise_patterns = [
        # Only filter if completely unintelligible electronic noise
        "zzzzzzzzzzz", "ssssssssss", "ffffff"
    ]
    
    cleaned_lower = cleaned.lower()
    
    # Be extremely lenient - accept almost everything
    # Background noise from: animals, vehicles, wind, people nearby is NORMAL
    # We filter NOTHING as long as there's some speech content
    
    # Only reject if it's pure repeated noise with no meaning
    if any(pattern in cleaned_lower for pattern in extreme_noise_patterns):
        logger.warning("Extreme meaningless noise detected")
        return False, "", "कृपया थोड़ा स्पष्ट रूप से बोलें।"
    
    # ✅ ACCEPT EVERYTHING - Be incredibly patient with farmers in real field conditions
    # Background sounds, animals, vehicles, partial words, hesitations = ALL ACCEPTABLE
    
    return True, cleaned, ""


def validate_field_name(field_name):
    """Validate field name for security"""
    if field_name not in ALLOWED_FARMER_FIELDS:
        logger.error(f"Invalid field name attempted: {field_name}")
        raise ValueError(f"Invalid field name: {field_name}")
    return True


def save_chat_message(db, farmer_id, call_id, call_sid, message, sender="farmer", msg_type="speech"):
    """Save chat message to database"""
    try:
        chat = ChatHistory(
            farmer_id=farmer_id,
            call_id=call_id,
            call_sid=call_sid,
            message_text=message,
            sender=sender,
            message_type=msg_type
        )
        db.add(chat)
        return safe_db_commit(db, "Failed to save chat message")
    except Exception as e:
        logger.error(f"Failed to save chat message: {str(e)}")
        return False


def detect_and_handle_interruption(farmer, speech, db):
    """
    Detect if farmer interrupted AI speech and handle appropriately
    
    Returns:
        tuple: (is_interruption: bool, response: TwiML response or None)
    """
    if not farmer.ai_speaking:
        return False, None
    
    logger.info(f"Farmer interrupted AI speech: {speech[:50]}")
    
    # Mark that AI was interrupted
    farmer.ai_speaking = False
    if not safe_db_commit(db, "Failed to update interruption state"):
        logger.error("Failed to mark AI as interrupted")
    
    # Ignore the interruption and continue with the stored response
    if farmer.interrupted_response:
        logger.info("Continuing interrupted AI response")
        response = resume_interrupted_response(farmer)
        return True, response
    
    return True, None


def resume_interrupted_response(farmer):
    """
    Resume AI response from where it was interrupted
    
    Returns:
        TwiML response to continue speaking
    """
    if not farmer.interrupted_response:
        logger.warning("No interrupted response to resume")
        return None
    
    # Get the remaining part of the response
    full_response = farmer.interrupted_response
    position = farmer.ai_response_position or 0
    
    # Split response into sentences for better continuation
    sentences = full_response.split('।')  # Split on Hindi sentence terminator
    if len(sentences) <= 1:
        # If no sentence terminators, split on spaces
        sentences = full_response.split()
    
    # Find where to resume from
    remaining_text = []
    current_pos = 0
    
    for sentence in sentences:
        if current_pos >= position:
            remaining_text.append(sentence)
        current_pos += len(sentence) + 1  # +1 for space/terminator
    
    if not remaining_text:
        # If position is beyond the text, start from beginning
        remaining_text = sentences
    
    # Continue from the next logical point
    continuation_text = '।'.join(remaining_text[:3])  # Take next 3 sentences
    
    if not continuation_text.strip():
        # If nothing to continue, clear the interrupted response
        farmer.interrupted_response = None
        farmer.ai_response_position = 0
        return None
    
    # Update position for next continuation
    farmer.ai_response_position += len(continuation_text)
    
    # If we've reached the end, clear the interrupted response
    if farmer.ai_response_position >= len(full_response):
        farmer.interrupted_response = None
        farmer.ai_response_position = 0
    
    logger.info(f"Resuming AI response from position {farmer.ai_response_position}")
    
    return create_non_interruptible_say(continuation_text)


def store_ai_response_for_interruption(farmer, response_text, db):
    """
    Store AI response that can be resumed if interrupted
    
    Args:
        farmer: Farmer object
        response_text: Full AI response text
        db: Database session
    """
    farmer.ai_speaking = True
    farmer.interrupted_response = response_text
    farmer.ai_response_position = 0
    if safe_db_commit(db, "Failed to store AI response"):
        logger.info(f"Stored AI response for potential interruption: {response_text[:100]}...")
    else:
        logger.error("Failed to store AI response for interruption")


def clear_interruption_state(farmer, db):
    """
    Clear interruption state when AI completes speaking
    
    Args:
        farmer: Farmer object
        db: Database session
    """
    farmer.ai_speaking = False
    farmer.interrupted_response = None
    farmer.ai_response_position = 0
    if safe_db_commit(db, "Failed to clear interruption state"):
        logger.info("Cleared AI interruption state")
    else:
        logger.error("Failed to clear interruption state")


# ============== STATE HANDLERS ==============

def handle_asking_questions_state(farmer, call, speech, db):
    """Handle the asking questions state"""
    current_q_id = farmer.current_question_id
    
    # Bounds check
    if current_q_id < 0 or current_q_id >= len(QUESTIONS):
        logger.error(f"Invalid question ID: {current_q_id}")
        return create_non_interruptible_say("क्षमा करें, कुछ गलत हुआ।", call.id if 'call' in locals() else None)
    
    # If no speech provided, this shouldn't happen - timeout should be handled before
    if not speech:
        logger.warning("handle_asking_questions_state called with empty speech")
        # Ask the same question again
        current_question = QUESTIONS[current_q_id]
        question_text = current_question["question"]
        return create_gather_block(question_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db, question_id=current_q_id)
    
    current_question = QUESTIONS[current_q_id]
    field_name = current_question["field"]
    
    # Validate field name for security
    try:
        validate_field_name(field_name)
    except ValueError as e:
        logger.error(f"Field validation failed: {str(e)}")
        return create_non_interruptible_say("सिस्टम में समस्या है।", call.id if 'call' in locals() else None)
    
    # Save answer
    logger.info(f"Setting farmer.{field_name} = {speech[:100]}")
    setattr(farmer, field_name, speech)
    
    next_q_id = current_q_id + 1
    
    # Check if more questions remain
    if next_q_id < len(QUESTIONS):
        logger.info(f"Moving to next question: {next_q_id}")
        farmer.current_question_id = next_q_id
        db.commit()
        
        next_question = QUESTIONS[next_q_id]["question"]
        return create_gather_block(next_question, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db, question_id=next_q_id)
    
    # All questions answered - trigger RAG pipeline
    logger.info("All questions answered - triggering RAG pipeline")
    return process_problem_with_rag(farmer, call, db)


def rag_query_with_timeout(question: str, timeout_seconds: int = 30) -> tuple[str, bool]:
    """RAG query with timeout to prevent hanging"""
    try:
        from app.rag.pinecone_query import rag_query
        
        # Run RAG query with timeout using asyncio.run
        async def run_rag():
            return rag_query(question)
        
        try:
            result = asyncio.run(asyncio.wait_for(run_rag(), timeout=timeout_seconds))
            return result
        except asyncio.TimeoutError:
            logger.error(f"RAG query timed out after {timeout_seconds}s")
            return "क्षमा करें, सिस्टम धीमा चल रहा है। कृपया बाद में कोशिश करें।", False
        except Exception as e:
            logger.error(f"RAG query error: {str(e)}")
            return "क्षमा करें, कुछ तकनीकी समस्या आ गई है।", False
            
    except Exception as e:
        logger.error(f"RAG query failed: {str(e)}")
        return "क्षमा करें, कुछ तकनीकी समस्या आ गई है।", False


def process_problem_with_rag(farmer, call, db):
    """Process farmer's problem with RAG system"""
    problem = getattr(farmer, "problem", "")
    logger.info(f"Processing problem: {problem[:100]}")
    
    # Check if we've exceeded maximum problem attempts
    if not hasattr(farmer, 'problem_attempts'):
        farmer.problem_attempts = 0
    
    if farmer.problem_attempts >= MAX_PROBLEM_ATTEMPTS:
        logger.warning(f"Maximum problem attempts reached: {farmer.problem_attempts}")
        response_text = "मैं आपकी समस्या को समझने में असमर्थ हूँ। यदि आप चाहें तो मैं आपको विशेषज्ञ से संपर्क करने के लिए नंबर दे सकती हूँ।"
        farmer.conversation_state = "offer_expert"
        farmer.problem_attempts = 0  # Reset for next time
        safe_db_commit(db, "Failed to update problem attempts")
        
        return create_gather_block(
            response_text, 
            call.id, 
            timeout=10,
            max_speech_time=30,
            farmer_id=farmer.id, 
            call_sid=call.call_sid, 
            db=db
        )
    
    # ✅ ACCEPT SHORT PROBLEMS - Even brief descriptions are valid
    if not problem or len(problem.strip()) < 1:
        logger.warning("Problem statement is empty")
        rag_answer = "कृपया अपनी समस्या के बारे में बताएं।"
        is_valid = False
    else:
        try:
            # Import RAG only when needed
            logger.info("Calling RAG pipeline with timeout...")
            rag_answer, is_valid = rag_query_with_timeout(problem, timeout_seconds=30)
            
            logger.info(f"RAG response - Valid: {is_valid}, Length: {len(rag_answer)}")
            
            if not rag_answer:
                logger.warning("RAG returned empty answer")
                rag_answer = "माफ कीजिए, पर्याप्त जानकारी उपलब्ध नहीं है।"
                is_valid = False
            
            # Store RAG answer
            farmer.rag_answer = rag_answer
            
        except Exception as e:
            logger.error(f"RAG query failed: {str(e)}", exc_info=True)
            rag_answer = "क्षमा करें, कुछ तकनीकी समस्या आ गई है। कृपया बाद में कोशिश करें।"
            is_valid = False
    
    # Check if answer is null/invalid and implement question repetition logic
    if not is_valid or not rag_answer or rag_answer.strip() == "":
        logger.warning("Received null/invalid answer - implementing question repetition")
        
        # Increment problem attempts counter
        farmer.problem_attempts += 1
        
        # Check if we've exceeded maximum retries (3 attempts)
        if farmer.problem_attempts >= 3:  # Allow original question + 2 repeats = 3 total attempts
            logger.info("Maximum retry attempts reached, moving to expert offer")
            farmer.problem_attempts = 0  # Reset counter
            farmer.last_question = None  # Clear stored question
            response_text = "मुझे आपकी समस्या के बारे में पर्याप्त जानकारी नहीं मिल रही है। यदि आप चाहें तो मैं आपको विशेषज्ञ से संपर्क करने के लिए नंबर दे सकती हूँ।"
            farmer.conversation_state = "offer_expert"
            safe_db_commit(db, "Failed to update conversation state")
            
            return create_gather_block(
                response_text, 
                call.id, 
                timeout=10,
                max_speech_time=30,
                farmer_id=farmer.id, 
                call_sid=call.call_sid, 
                db=db
            )
        
        logger.info(f"Repeating question - attempt {farmer.problem_attempts}")
        
        # Store the current problem if not already stored
        if not farmer.last_question:
            farmer.last_question = problem
        
        # Create repetition message
        if farmer.problem_attempts == 1:
            response_text = f"मुझे आपकी समस्या '{problem}' के बारे में पर्याप्त जानकारी नहीं मिल रही है। क्या आप इसे अलग तरीके से बता सकते हैं?"
        else:
            response_text = f"मैं अभी भी आपकी समस्या को समझने की कोशिश कर रही हूँ। क्या आप अपनी समस्या को और सरल शब्दों में बता सकते हैं?"
        
        safe_db_commit(db, "Failed to update problem attempts")
        
        return create_gather_block(
            response_text, 
            call.id, 
            timeout=15,
            max_speech_time=45,
            farmer_id=farmer.id, 
            call_sid=call.call_sid, 
            db=db
            # Note: We're NOT setting question_id here since we want to stay in the same state
        )
    
    # Reset retry counter on successful answer
    farmer.problem_attempts = 0
    farmer.last_question = None
    
    # Process RAG answer and determine next state
    response_text, next_state = process_rag_answer(rag_answer, is_valid)
    farmer.conversation_state = next_state
    safe_db_commit(db, "Failed to update conversation state")
    
    logger.info(f"Moving to state: {next_state}")
    
    # Store RAG response for interruption handling before creating gather block
    store_ai_response_for_interruption(farmer, response_text, db)
    
    # Longer timeout for RAG answers as they can be detailed
    # AI should speak until complete - no barge-in allowed
    return create_gather_block(
        response_text, 
        call.id, 
        timeout=10,  # Longer timeout for farmer response after AI answer
        max_speech_time=60,  # Allow farmer 60 seconds to respond to AI
        farmer_id=farmer.id, 
        call_sid=call.call_sid, 
        db=db,
        barge_in=False  # AI should not be interruptible during RAG answer
    )


# ============== MAIN ENDPOINTS ==============

@router.post("/incoming")
async def incoming(request: Request, db: Session = Depends(get_db)):
    """
    Handle incoming call from Twilio
    Create farmer record if new, ask first question
    """
    try:
        body = await request.form()
        phone = body.get("From")
        call_sid = body.get("CallSid")
        
        if not phone or not call_sid:
            logger.error("Missing phone or call_sid")
            return create_non_interruptible_say("कॉल जानकारी नहीं मिली।")
        
        logger.info(f"Incoming call from {phone}, SID: {call_sid}")

        # Get or create farmer
        farmer = db.query(Farmer).filter(Farmer.phone_number == phone).first()

        if not farmer:
            logger.info(f"Creating new farmer record for {phone}")
            farmer = Farmer(
                phone_number=phone,
                current_question_id=0,
                waiting_for_confirmation=False,
                conversation_state=ConversationState.ASKING_QUESTIONS.value
            )
            db.add(farmer)
            db.flush()
        else:
            logger.info(f"Found existing farmer: {farmer.name} (ID: {farmer.id})")
            
            # Check if farmer has complete data
            has_complete_data = all([
                getattr(farmer, 'name', None),
                getattr(farmer, 'village', None),
                getattr(farmer, 'district', None),
                getattr(farmer, 'state', None),
                getattr(farmer, 'land_in_acres', None),
                getattr(farmer, 'crop_type', None)
            ])
            
            if has_complete_data:
                logger.info("Farmer has complete data - skipping to problem")
                farmer.conversation_state = ConversationState.ASK_PROBLEM.value
                farmer.current_question_id = len(QUESTIONS)  # Skip all questions
            else:
                logger.info("Farmer data incomplete - starting questions")
                # Find first unanswered question
                for i, q in enumerate(QUESTIONS):
                    field_name = q["field"]
                    if not getattr(farmer, field_name, None):
                        farmer.current_question_id = i
                        break
                else:
                    farmer.current_question_id = 0
                
                farmer.conversation_state = ConversationState.ASKING_QUESTIONS.value
            
            farmer.waiting_for_confirmation = False

        # Create call record
        # Check if call with this SID already exists (handle retries)
        existing_call = db.query(CallHistory).filter(CallHistory.call_sid == call_sid).first()
        if existing_call:
            logger.info(f"Call SID {call_sid} already exists, using existing call record")
            call = existing_call
        else:
            call = CallHistory(
                farmer_id=farmer.id,
                call_sid=call_sid,
                started_at=datetime.utcnow()
            )
            db.add(call)
            db.commit()
            db.refresh(call)
            logger.info(f"Call record created: {call.id}")

        # Ask first question or skip to problem
        if farmer.conversation_state == ConversationState.ASK_PROBLEM.value:
            # Farmer has complete data - ask for problem directly
            return create_gather_block("कृपया अपनी समस्या बताएं।", call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db, question_id=6)
        else:
            # Ask first question
            first_question = QUESTIONS[farmer.current_question_id]["question"]
            return create_gather_block(first_question, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db, question_id=farmer.current_question_id)

    except Exception as e:
        logger.error(f"Incoming call error: {str(e)}", exc_info=True)
        db.rollback()
        return create_non_interruptible_say("कृपया बाद में कोशिश करें।")


@router.post("/handle/{call_id}")
async def handle(call_id: int, request: Request, db: Session = Depends(get_db)):
    """
    Handle farmer responses during the call
    Follows strict conversation flow with noise filtering
    """
    try:
        # Check call duration first
        call = db.get(CallHistory, call_id)
        if not call:
            logger.error(f"Call record not found: {call_id}")
            return create_non_interruptible_say("कॉल रिकॉर्ड नहीं मिला।")
        
        # Check if call has exceeded maximum duration
        if check_call_duration(call, db):
            logger.info("Call ended due to maximum duration")
            return create_non_interruptible_say("कॉल समय सीमा समाप्त हो गई है। कृपया बाद में कोशिश करें।")
        
        body = await request.form()
        speech = (body.get("SpeechResult") or "").strip()
        confidence = body.get("Confidence")  # Twilio provides confidence score
        
        # ✅ FIX HINDI ENCODING - Fix Unicode issues from Twilio speech recognition
        speech = fix_hindi_encoding(speech)
        
        logger.info(f"Handle request - Call ID: {call_id}, Speech length: {len(speech)}, Confidence: {confidence}")
        logger.info(f"Speech preview: {speech[:100]}")
        
        farmer = db.get(Farmer, call.farmer_id)
        if not farmer:
            logger.error(f"Farmer record not found for call: {call_id}")
            return create_non_interruptible_say("किसान रिकॉर्ड नहीं मिला।")

        logger.info(f"State: {farmer.conversation_state}, Q ID: {farmer.current_question_id}, Total Attempts: {getattr(farmer, 'total_attempts', 0)}")

        # ============== HANDLE INTERRUPTIONS FIRST ==============
        # Check if farmer interrupted AI speech
        if speech:
            is_interruption, interruption_response = detect_and_handle_interruption(farmer, speech, db)
            if is_interruption and interruption_response:
                logger.info("Farmer interrupted AI - continuing response")
                return interruption_response
            elif is_interruption:
                logger.info("Farmer interrupted AI - no response to continue")
                # Fall through to normal processing if no continuation available

        # ============== HANDLE NO SPEECH (TIMEOUT) ==============
        # If SpeechResult is empty, farmer didn't respond within timeout
        # Never process empty speech - always repeat or move forward
        if not speech:
            logger.warning(f"No speech detected - timeout occurred")
            logger.info(f"Last question: {farmer.last_question[:50] if farmer.last_question else 'None'}")
            logger.info(f"Repeat count: {farmer.repeat_count}, Max repeats: {MAX_REPEATS}")
            
            # For ASKING_QUESTIONS state
            if farmer.conversation_state == ConversationState.ASKING_QUESTIONS.value:
                # Check total attempts to prevent infinite loops
                if not hasattr(farmer, 'total_attempts'):
                    farmer.total_attempts = 0
                
                farmer.total_attempts += 1
                
                if farmer.total_attempts >= MAX_TOTAL_ATTEMPTS:
                    logger.warning(f"Maximum total attempts reached: {farmer.total_attempts}")
                    response_text = "मैं समझ नहीं पा रही हूँ। यदि आप चाहें तो मैं आपको विशेषज्ञ से संपर्क करने के लिए नंबर दे सकती हूँ।"
                    farmer.conversation_state = "offer_expert"
                    farmer.total_attempts = 0
                    safe_db_commit(db, "Failed to update total attempts")
                    
                    return create_gather_block(
                        response_text, 
                        call.id, 
                        timeout=10,
                        max_speech_time=30,
                        farmer_id=farmer.id, 
                        call_sid=call.call_sid, 
                        db=db
                    )
                
                if farmer.repeat_count < MAX_REPEATS:
                    farmer.repeat_count += 1
                    safe_db_commit(db, "Failed to update repeat count")
                    logger.info(f"Repeating question (attempt {farmer.repeat_count + 1}): Q{farmer.current_question_id}")
                    
                    # Get the question to repeat
                    if farmer.current_question_id < len(QUESTIONS):
                        repeat_question = QUESTIONS[farmer.current_question_id]["question"]
                        repeat_message = f"कृपया दोबारा बताएं। {repeat_question}"
                    else:
                        repeat_message = "कृपया दोबारा बताएं।"
                    
                    return create_gather_block(
                        repeat_message, 
                        call.id, 
                        farmer_id=farmer.id, 
                        call_sid=call.call_sid, 
                        db=db,
                        question_id=farmer.current_question_id
                    )
                else:
                    logger.warning("Max repeats reached - staying on same question")
                    # Reset repeat count but stay on same question until answered
                    farmer.repeat_count = 0
                    safe_db_commit(db, "Failed to reset repeat count")
                    
                    # Ask the same question again
                    if farmer.current_question_id < len(QUESTIONS):
                        same_question = QUESTIONS[farmer.current_question_id]["question"]
                        return create_gather_block(
                            same_question, 
                            call.id, 
                            farmer_id=farmer.id, 
                            call_sid=call.call_sid, 
                            db=db,
                            question_id=farmer.current_question_id
                        )
                    else:
                        return create_gather_block(
                            "कृपया अपनी समस्या बताएं।", 
                            call.id, 
                            farmer_id=farmer.id, 
                            call_sid=call.call_sid, 
                            db=db,
                            question_id=6
                        )
            
            # For ASK_PROBLEM state - repeat problem question on timeout
            elif farmer.conversation_state == ConversationState.ASK_PROBLEM.value:
                if farmer.repeat_count < MAX_REPEATS:
                    farmer.repeat_count += 1
                    safe_db_commit(db, "Failed to update problem repeat count")
                    logger.info(f"Repeating problem question (attempt {farmer.repeat_count + 1})")
                    
                    repeat_message = f"कृपया दोबारा बताएं। कृपया अपनी समस्या बताएं।"
                    
                    return create_gather_block(
                        repeat_message, 
                        call.id, 
                        farmer_id=farmer.id, 
                        call_sid=call.call_sid, 
                        db=db,
                        question_id=6
                    )
                else:
                    logger.warning("Max repeats reached for problem question - staying on same question")
                    # Reset repeat count but stay on same question until answered
                    farmer.repeat_count = 0
                    safe_db_commit(db, "Failed to reset problem repeat count")
                    
                    # Ask the same problem question again
                    return create_gather_block(
                        "कृपया अपनी समस्या बताएं।", 
                        call.id, 
                        farmer_id=farmer.id, 
                        call_sid=call.call_sid, 
                        db=db,
                        question_id=6
                    )
            # For other states - will be handled in state machine below

        # ============== VALIDATE SPEECH INPUT ==============
        # Only validate if there's actual speech
        if speech:
            is_valid, cleaned_speech, error_msg = validate_speech_input(speech, confidence)
            
            if not is_valid:
                logger.warning(f"Invalid speech input: {error_msg}")
                # Be patient with unclear responses - allow unlimited repeats
                if farmer.repeat_count < MAX_REPEATS:
                    farmer.repeat_count += 1
                    db.commit()
                    logger.info(f"Repeating due to unclear speech (attempt {farmer.repeat_count + 1})")
                    
                    # Simple patient repetition message
                    repeat_message = f"कृपया दोबारा बताएं। {farmer.last_question if farmer.last_question else 'कृपया स्पष्ट बोलें।'}"
                    
                    return create_gather_block(
                        repeat_message,
                        call.id,
                        timeout=8,  # Slightly longer timeout for repetition
                        farmer_id=farmer.id, 
                        call_sid=call.call_sid, 
                        db=db,
                        question_id=farmer.current_question_id if farmer.conversation_state == ConversationState.ASKING_QUESTIONS.value else None
                    )
                else:
                    # Max repeats reached - stay on same question until answered
                    logger.info("Max repeats reached for unclear speech - staying on same question")
                    farmer.repeat_count = 0
                    db.commit()
                    
                    # Stay on same question until farmer gives valid answer
                    if farmer.conversation_state == ConversationState.ASKING_QUESTIONS.value:
                        if farmer.current_question_id < len(QUESTIONS):
                            same_question = QUESTIONS[farmer.current_question_id]["question"]
                            return create_gather_block(
                                same_question, 
                                call.id, 
                                farmer_id=farmer.id, 
                                call_sid=call.call_sid, 
                                db=db,
                                question_id=farmer.current_question_id
                            )
                        else:
                            return create_gather_block(
                                "कृपया अपनी समस्या बताएं।", 
                                call.id, 
                                farmer_id=farmer.id, 
                                call_sid=call.call_sid, 
                                db=db,
                                question_id=6
                            )
                    else:
                        # For other states, provide a simple prompt
                        return create_gather_block(
                            "कृपया हाँ या नहीं में जवाब दें।", 
                            call.id,
                            timeout=10,
                            farmer_id=farmer.id, 
                            call_sid=call.call_sid, 
                            db=db
                        )
            
            speech = cleaned_speech  # Use cleaned speech
            
            # Save valid speech to chat history
            save_chat_message(db, farmer.id, call.id, call.call_sid, speech)
        else:
            # No speech to process, but we have a last_question so this was a timeout
            # This is already handled above, so we can continue
            pass

        # ============== STATE MACHINE ==============
        
        current_state = farmer.conversation_state
        
        # STATE 1: Asking basic questions
        if current_state == ConversationState.ASKING_QUESTIONS.value:
            return handle_asking_questions_state(farmer, call, speech, db)

        # STATE 2: Confirm answer
        elif current_state == ConversationState.CONFIRM_ANSWER.value:
            response_text, next_state = handle_answer_confirmation(speech)
            farmer.conversation_state = next_state
            db.commit()

            logger.info(f"Confirmation response: {next_state}")

            if next_state == ConversationState.ASK_MORE.value:
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)
            elif next_state == ConversationState.OFFER_EXPERT.value:
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)
            else:  # clarify_answer
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)

        # STATE 3: Ask if farmer wants more questions
        elif current_state == ConversationState.ASK_MORE.value:
            response_text, next_state = handle_ask_more_question(speech)
            farmer.conversation_state = next_state
            db.commit()

            logger.info(f"Ask more response: {next_state}")

            if next_state == ConversationState.ASK_PROBLEM.value:
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)
            elif next_state == ConversationState.END_CALL.value:
                return create_non_interruptible_say(response_text)
            else:  # clarify
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)

        # STATE 4: Offer expert contact
        elif current_state == ConversationState.OFFER_EXPERT.value:
            response_text, next_state = handle_expert_offer(speech)
            farmer.conversation_state = next_state
            db.commit()

            logger.info(f"Expert offer response: {next_state}")

            if next_state == ConversationState.PROVIDE_NUMBER.value:
                full_response = f"{response_text} क्या आप कुछ और पूछना चाहते हैं?"
                return create_gather_block(full_response, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)
            elif next_state == ConversationState.ASK_MORE.value:
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)
            else:  # clarify
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)

        # STATE 5: After providing expert number
        elif current_state == ConversationState.PROVIDE_NUMBER.value:
            response_text, next_state = handle_after_expert_number(speech)
            farmer.conversation_state = next_state
            db.commit()

            logger.info(f"After expert number response: {next_state}")

            if next_state == ConversationState.ASK_PROBLEM.value:
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)
            elif next_state == ConversationState.END_CALL.value:
                return create_non_interruptible_say(response_text)
            else:  # clarify
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)

        # STATE 6: New problem asked
        elif current_state == ConversationState.ASK_PROBLEM.value:
            # Handle empty speech in problem state
            if not speech:
                logger.warning("No speech in ASK_PROBLEM state - repeating question")
                if farmer.repeat_count < MAX_REPEATS:
                    farmer.repeat_count += 1
                    db.commit()
                    logger.info(f"Repeating problem question (attempt {farmer.repeat_count + 1} of 2)")
                    return create_gather_block(
                        "कृपया अपनी समस्या बताएं।",
                        call.id,
                        timeout=30,
                        max_speech_time=30,
                        speech_timeout=5,  # Early continuation
                        farmer_id=farmer.id,
                        call_sid=call.call_sid,
                        db=db,
                        question_id=6
                    )
                else:
                    # After 1 repeat exhausted, keep asking infinitely
                    logger.info("1 repeat exhausted for problem - continuing with infinite retries")
                    farmer.repeat_count = 0
                    db.commit()
                    return create_gather_block(
                        "कृपया अपनी समस्या बताएं।",
                        call.id,
                        timeout=30,
                        max_speech_time=30,
                        speech_timeout=5,  # Early continuation
                        farmer_id=farmer.id,
                        call_sid=call.call_sid,
                        db=db,
                        question_id=6
                    )
            
            logger.info(f"Processing new problem: {speech[:100]}")
            farmer.problem = speech
            return process_problem_with_rag(farmer, call, db)

        # STATE 7: No sufficient information
        elif current_state == ConversationState.NO_INFO.value:
            response_text, next_state = handle_expert_offer(speech)
            farmer.conversation_state = next_state
            db.commit()

            logger.info(f"No info response: {next_state}")

            if next_state == ConversationState.PROVIDE_NUMBER.value:
                full_response = f"{response_text} क्या आप कुछ और पूछना चाहते हैं?"
                return create_gather_block(full_response, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)
            elif next_state == ConversationState.ASK_MORE.value:
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)
            else:  # clarify
                return create_gather_block(response_text, call.id, farmer_id=farmer.id, call_sid=call.call_sid, db=db)

        # Unknown state
        else:
            logger.error(f"Unknown conversation state: {current_state}")
            return create_non_interruptible_say("कुछ गलत हुआ। कृपया बाद में कोशिश करें।")

    except Exception as e:
        logger.error(f"Handle request error: {str(e)}", exc_info=True)
        db.rollback()
        return create_non_interruptible_say("सर्वर में समस्या है। कृपया बाद में प्रयास करें।")


@router.post("/status")
async def call_status(request: Request, db: Session = Depends(get_db)):
    """
    Handle Twilio call status callbacks with enhanced monitoring
    """
    try:
        body = await request.form()
        call_sid = body.get("CallSid")
        call_status = body.get("CallStatus")
        
        logger.info(f"Call status update - SID: {call_sid}, Status: {call_status}")
        
        if call_sid:
            call = db.query(CallHistory).filter(CallHistory.call_sid == call_sid).first()
            if call:
                # Calculate call duration for monitoring
                if call_status in ["completed", "failed", "busy", "no-answer"]:
                    if call.started_at:
                        duration = (datetime.utcnow() - call.started_at).total_seconds()
                        logger.info(f"Call duration: {duration:.2f}s for call {call.id}")
                        
                        # Log unusually long or short calls for monitoring
                        if duration > 1500:  # 25 minutes
                            logger.warning(f"Unusually long call: {duration:.2f}s")
                        elif duration < 10:  # 10 seconds
                            logger.warning(f"Unusually short call: {duration:.2f}s")
                
                if call_status == "completed":
                    call.ended_at = datetime.utcnow()
                    call.status = "completed"
                elif call_status in ["failed", "busy", "no-answer"]:
                    call.status = call_status
                    call.ended_at = datetime.utcnow()
                
                safe_db_commit(db, "Failed to update call status")
                logger.info(f"Updated call {call.id} status to {call_status}")
        
        return Response(status_code=200)
        
    except Exception as e:
        logger.error(f"Status callback error: {str(e)}", exc_info=True)
        return Response(status_code=200)  # Always return 200 to Twilio