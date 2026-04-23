# ===== CONSTANTS =====
NO_INFO = "मेरे पास इस प्रश्न की पर्याप्त जानकारी नहीं है। यदि आप चाहें तो मैं आपको संपर्क करने के लिए एक नंबर दे सकती हूँ।"
CONFIRM_ANSWER = "क्या आप मेरे जवाब से सहमत हैं?"
END_CALL = "धन्यवाद। आपका दिन शुभ हो।"
ASK_MORE = "क्या आप कुछ और पूछना चाहते हैं?"
OFFER_EXPERT = "यदि आप चाहें तो मैं आपको विशेषज्ञ से संपर्क करने के लिए नंबर दे सकती हूँ।"
EXPERT_NUMBER = "आप 9770737240 पर संपर्क कर सकते हैं।"
ASK_NEXT_QUESTION = "कृपया अपना प्रश्न पूछिए।"
CLARIFY_RESPONSE = "कृपया हां या नहीं में जवाब दें।"

YES_WORDS = ["ha", "haan", "yes", "हाँ", "हां", "ठीक", "बिल्कुल", "सहमत", "ji", "जी", "हाँजी", "जी", "य"]
NO_WORDS = ["na", "nahi", "no", "नहीं", "नही", "ना", "नाही"]

# ===== HELPERS =====
def is_yes(text: str) -> bool:
    """Check if text indicates affirmative response"""
    text_lower = text.lower().strip()
    return any(w in text_lower for w in YES_WORDS)

def is_no(text: str) -> bool:
    """Check if text indicates negative response"""
    text_lower = text.lower().strip()
    return any(w in text_lower for w in NO_WORDS)

def is_valid_rag_answer(answer: str | None) -> bool:
    """Check if RAG answer is valid and helpful"""
    if not answer:
        return False

    bad_phrases = [
        "उपलब्ध नहीं",
        "not available",
        "no answer",
        "तकनीकी समस्या",
        "Answer not found",
        "cannot find"
    ]

    answer_lower = answer.lower()
    if any(p in answer_lower for p in bad_phrases):
        return False

    # Accept shorter answers - minimum 10 characters instead of 20
    return len(answer.strip()) >= 10

# ===== CONVERSATION FLOW HANDLERS =====

def handle_answer_confirmation(speech: str) -> tuple[str, str]:
    """
    Handle farmer's response to: क्या आप मेरे जवाब से सहमत हैं?
    Now accepts ANY speech and moves to ask_more state
    Returns: (response_text, next_state)
    """
    # ✅ ACCEPT ANY SPEECH - Don't restrict to yes/no only
    # Farmers should be able to say anything they want
    if is_yes(speech):
        return ASK_MORE, "ask_more"
    elif is_no(speech):
        return OFFER_EXPERT, "offer_expert"
    else:
        # If farmer says something else, treat it as they want to continue
        return ASK_MORE, "ask_more"

def handle_ask_more_question(speech: str) -> tuple[str, str]:
    """
    Handle farmer's response to: क्या आप कुछ और पूछना चाहते हैं?
    Now accepts ANY speech and moves appropriately
    Returns: (response_text, next_state)
    """
    # ✅ ACCEPT ANY SPEECH - Don't restrict to yes/no only
    if is_yes(speech):
        return ASK_NEXT_QUESTION, "ask_problem"
    elif is_no(speech):
        return END_CALL, "end_call"
    else:
        # If farmer says something else, they likely want to ask more
        return ASK_NEXT_QUESTION, "ask_problem"

def handle_expert_offer(speech: str) -> tuple[str, str]:
    """
    Handle farmer's response to expert contact offer
    Now accepts ANY speech and moves appropriately
    Returns: (response_text, next_state)
    """
    # ✅ ACCEPT ANY SPEECH - Don't restrict to yes/no only
    if is_yes(speech):
        return EXPERT_NUMBER, "provide_number"
    elif is_no(speech):
        return ASK_MORE, "ask_more"
    else:
        # If farmer says something else, they might want to know more
        return EXPERT_NUMBER, "provide_number"

def handle_after_expert_number(speech: str) -> tuple[str, str]:
    """
    Handle farmer's response after providing expert number
    Now accepts ANY speech and moves appropriately
    Returns: (response_text, next_state)
    """
    # ✅ ACCEPT ANY SPEECH - Don't restrict to yes/no only
    if is_yes(speech):
        return ASK_NEXT_QUESTION, "ask_problem"
    elif is_no(speech):
        return END_CALL, "end_call"
    else:
        # If farmer says something else, they likely want to continue
        return ASK_NEXT_QUESTION, "ask_problem"

def process_rag_answer(rag_answer: str, valid: bool) -> tuple[str, str]:
    """
    Process RAG answer and add confirmation question
    Returns: (response_with_confirmation, state)
    """
    if not valid or not is_valid_rag_answer(rag_answer):
        return NO_INFO, "no_info"
    
    return f"{rag_answer} {CONFIRM_ANSWER}", "confirm_answer"
