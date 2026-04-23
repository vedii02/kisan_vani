"""
Timeout wrapper for RAG system to prevent hanging
"""
import asyncio
import logging
from typing import Tuple

logger = logging.getLogger(__name__)

async def rag_query_with_timeout(question: str, rag_query_func, timeout_seconds: int = 30) -> Tuple[str, bool]:
    """
    Run RAG query with timeout to prevent system hanging
    
    Args:
        question: The farmer's question/problem
        rag_query_func: The RAG query function to call
        timeout_seconds: Maximum time to wait for response
        
    Returns:
        tuple: (answer: str, is_valid: bool)
    """
    try:
        # Run RAG query with timeout
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def run_rag():
            return rag_query_func(question)
        
        try:
            result = await asyncio.wait_for(run_rag(), timeout=timeout_seconds)
            return result
        except asyncio.TimeoutError:
            logger.error(f"RAG query timed out after {timeout_seconds}s")
            return "क्षमा करें, सिस्टम धीमा चल रहा है। कृपया बाद में कोशिश करें।", False
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"RAG query failed: {str(e)}")
        return "क्षमा करें, कुछ तकनीकी समस्या आ गई है।", False
