"""
Legacy RAG Query Module
This module provides backward compatibility for existing code
that imports from app.rag.query
"""

# Import the actual RAG functionality from the new module
from app.rag.pinecone_query import (
    rag_query,
    generate_answer,
    retrieve_context,
    embed_query,
    _initialize_clients,
    get_openai_client,
    get_pinecone_client
)

# Re-export the main functions for backward compatibility
__all__ = [
    'rag_query',
    'generate_answer', 
    'retrieve_context',
    'embed_query',
    '_initialize_clients',
    'get_openai_client',
    'get_pinecone_client'
]

# Legacy function aliases for older code
def query_rag(question: str):
    """Legacy function name - use rag_query instead"""
    return rag_query(question)

def get_answer(query: str):
    """Legacy function name - use generate_answer instead"""
    return generate_answer(query)

print("⚠️  WARNING: app.rag.query is deprecated. Use app.rag.pinecone_query instead.")
