"""
Production Ready RAG Query (Pinecone SDK 6+)
- No hardcoded keys
- Single retrieval
- Compatible with latest OpenAI SDK and Pinecone SDK 6+
- Embedding dimension: 3072
- Lazy initialization to avoid early failures
"""

import os
import logging
from dotenv import load_dotenv
from pathlib import Path
from typing import Tuple

# Setup logging
logger = logging.getLogger(__name__)

# ===================== LOAD ENV =====================
env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(env_path)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "kisan-openai")

# Global clients - initialized lazily
_clients_initialized = False
_clients_cache = {"client": None, "index": None}

def _initialize_clients():
    """
    Lazy initialization of OpenAI and Pinecone clients
    This avoids early failures during module import
    """
    global _clients_initialized, _clients_cache
    
    if _clients_initialized:
        return True
    
    try:
        if not OPENAI_API_KEY:
            logger.error("OPENAI_API_KEY not set in environment")
            return False
        
        if not PINECONE_API_KEY:
            logger.error("PINECONE_API_KEY not set in environment")
            return False
        
        logger.info("Initializing RAG clients...")
        
        # ===================== INIT CLIENTS =====================
        from openai import OpenAI
        from pinecone import Pinecone, ServerlessSpec
        import httpx
        import os as os_module
        
        # Disable environment proxy detection to avoid httpx proxy issues  
        old_trust_env = os_module.environ.get('HTTPX_TRUST_ENV')
        try:
            os_module.environ['HTTPX_TRUST_ENV'] = '0'
            
            # OpenAI client - use explicit httpx.Client without proxies
            http_client = httpx.Client(trust_env=False)
            openai_client = OpenAI(api_key=OPENAI_API_KEY, http_client=http_client)
            logger.info("✓ OpenAI client initialized with custom httpx client")
        except Exception as e:
            logger.warning(f"Custom httpx client failed: {str(e)}")
            try:
                # Fallback: try without proxy (env variables might interfere)
                openai_client = OpenAI(api_key=OPENAI_API_KEY)
                logger.info("✓ OpenAI client initialized (fallback)")
            except Exception as e2:
                logger.error(f"Both methods failed: {str(e2)}")
                raise
        finally:
            # Restore original env setting
            if old_trust_env is not None:
                os_module.environ['HTTPX_TRUST_ENV'] = old_trust_env
            elif 'HTTPX_TRUST_ENV' in os_module.environ:
                del os_module.environ['HTTPX_TRUST_ENV']
        
        # Initialize Pinecone - this is the main client
        pc = Pinecone(api_key=PINECONE_API_KEY)
        logger.info("✓ Pinecone SDK initialized")
        
        # Verify index exists
        try:
            if pc.has_index(PINECONE_INDEX_NAME):
                logger.info(f"✓ Pinecone index exists: {PINECONE_INDEX_NAME}")
            else:
                logger.warning(f"Index {PINECONE_INDEX_NAME} not found, trying to create...")
                try:
                    pc.create_index(
                        name=PINECONE_INDEX_NAME,
                        dimension=3072,
                        metric="cosine",
                        spec=ServerlessSpec(cloud="aws", region="us-west-2")
                    )
                    logger.info(f"✓ Created index: {PINECONE_INDEX_NAME}")
                except Exception as e:
                    logger.warning(f"Could not create index: {str(e)}")
        except Exception as e:
            logger.warning(f"Could not verify index status: {str(e)}")
        
        logger.info("✓ Pinecone ready")
        
        # Store in cache dict
        # For Pinecone, we store the client itself
        # We'll create wrapper functions to handle index operations
        _clients_cache["client"] = openai_client
        _clients_cache["pinecone"] = pc  # Store the Pinecone client
        _clients_cache["index"] = None   # Placeholder
        
        _clients_initialized = True
        logger.info("RAG clients initialized successfully")
        return True
        
    except Exception as e:
        logger.error(f"Failed to initialize RAG clients: {str(e)}", exc_info=True)
        _clients_cache["client"] = None
        _clients_cache["pinecone"] = None
        _clients_cache["index"] = None
        return False

def get_openai_client():
    """Get the OpenAI client, initializing if needed"""
    if not _initialize_clients():
        raise RuntimeError("RAG clients not initialized")
    return _clients_cache["client"]

def get_pinecone_client():
    """Get the Pinecone client, initializing if needed"""
    if not _initialize_clients():
        raise RuntimeError("RAG clients not initialized")
    return _clients_cache["pinecone"]


# ===================== EMBED =====================
def embed_query(query: str):
    """Embed a text query using OpenAI's embedding model"""
    if not _initialize_clients():
        raise RuntimeError("RAG clients not initialized")
    
    try:
        client = get_openai_client()
        response = client.embeddings.create(
            model="text-embedding-3-large",
            input=query
        )
        return response.data[0].embedding
    except Exception as e:
        logger.error(f"Embedding error: {str(e)}", exc_info=True)
        raise

# ===================== RETRIEVE =====================
def retrieve_context(query: str, top_k: int = 5):
    """Retrieve relevant context from Pinecone"""
    if not _initialize_clients():
        logger.error("Cannot retrieve context: RAG clients not initialized")
        return "", False
    
    try:
        pc = get_pinecone_client()
        query_vector = embed_query(query)
        
        # For Pinecone SDK v5+, get index directly from Pinecone client
        try:
            index = pc.Index(PINECONE_INDEX_NAME)
            logger.debug(f"Connected to Pinecone index: {PINECONE_INDEX_NAME}")
        except Exception as e:
            logger.error(f"Failed to connect to Pinecone index: {str(e)}")
            return "", False
        
        results = index.query(
            vector=query_vector,
            top_k=top_k,
            include_metadata=True
        )

        contexts = []
        for match in results.get("matches", []):
            score = match.get("score", 0)
            if score > 0.35 and "text" in match.get("metadata", {}):
                contexts.append(match["metadata"]["text"])

        context_text = "\n\n".join(contexts)
        has_context = len(contexts) > 0
        
        logger.info(f"Retrieved {len(contexts)} context chunks (score > 0.35)")
        
        return context_text, has_context
        
    except Exception as e:
        logger.error(f"Retrieval error: {str(e)}", exc_info=True)
        return "", False

# ===================== GENERATE =====================
def generate_answer(query: str):
    """Generate an answer using retrieved context and OpenAI"""
    if not _initialize_clients():
        logger.error("Cannot generate answer: RAG clients not initialized")
        return "तकनीकी समस्या। कृपया बाद में प्रयास करें।", False, ""
    
    try:
        client = get_openai_client()
        context, has_context = retrieve_context(query)

        if not has_context or not context.strip():
            logger.warning(f"No relevant context found for query: {query[:100]}")
            return "इस प्रश्न की पर्याप्त जानकारी नहीं है। आप कुछ और पूछिए।", False, context

        prompt = f"""आप एक कृषि विशेषज्ञ हैं।

संदर्भ:
{context}

प्रश्न:
{query}

उत्तर:"""

        logger.info(f"Generating answer for query (length: {len(query)})")
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "आप एक अनुभवी कृषि सलाहकार हैं।"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=500
        )
        answer = response.choices[0].message.content.strip()

        if "उपलब्ध नहीं" in answer or "जानकारी नहीं" in answer:
            logger.warning(f"LLM returned negative response for query: {query[:100]}")
            return "इस प्रश्न की पर्याप्त जानकारी नहीं है। आप कुछ और पूछिए।", False, context

        logger.info(f"Generated answer successfully (length: {len(answer)})")
        return answer, True, context

    except Exception as e:
        logger.error(f"Answer generation error: {str(e)}", exc_info=True)
        return "क्षमा करें, कुछ तकनीकी समस्या आ गई है।", False, ""

# ===================== MAIN FUNCTION =====================
def rag_query(question: str) -> Tuple[str, bool]:
    """Main RAG query function - returns (answer, is_valid)"""
    try:
        logger.info(f"RAG query received: {question[:100]}")
        answer, is_valid, _ = generate_answer(question)
        return answer, is_valid
    except Exception as e:
        logger.error(f"RAG query failed: {str(e)}", exc_info=True)
        return "क्षमा करें, कुछ तकनीकी समस्या आ गई है।", False


# ===================== PDF INDEXING =====================
def index_documents_from_file(file_path: str) -> bool:
    """
    Index PDF documents into Pinecone
    Extracts text, chunks it, embeds it, and uploads to Pinecone
    """
    if not _initialize_clients():
        logger.error("Cannot index documents: RAG clients not initialized")
        return False
    
    try:
        import pdfplumber
        
        logger.info(f"Starting PDF indexing: {file_path}")
        
        # Extract text from PDF
        extracted_text = ""
        with pdfplumber.open(file_path) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if text:
                    extracted_text += f"\n\n--- Page {page_num} ---\n{text}"
        
        if not extracted_text.strip():
            logger.warning(f"No text extracted from PDF: {file_path}")
            return False
        
        logger.info(f"Extracted {len(extracted_text)} characters from PDF")
        
        # Chunk the text
        chunks = _chunk_text(extracted_text)
        logger.info(f"Created {len(chunks)} text chunks")
        
        # Embed and index chunks
        pc = get_pinecone_client()
        
        # Get index object for upserting
        try:
            from pinecone.data.index import Index as DataIndex
            index = DataIndex(
                index_name=PINECONE_INDEX_NAME,
                api_key=PINECONE_API_KEY
            )
        except ImportError:
            try:
                from pinecone import Index as PineconeIndexClass
                index = PineconeIndexClass(
                    index_name=PINECONE_INDEX_NAME,
                    api_key=PINECONE_API_KEY
                )
            except Exception:
                try:
                    index = pc.Index(PINECONE_INDEX_NAME)
                except:
                    logger.error("Could not get index reference for upserting")
                    return False
        
        vectors = []
        for i, chunk in enumerate(chunks):
            try:
                embedding = embed_query(chunk)
                vector_id = f"pdf_{Path(file_path).stem}_{i}"
                vectors.append({
                    "id": vector_id,
                    "values": embedding,
                    "metadata": {
                        "text": chunk[:500],  # Store first 500 chars for reference
                        "full_text": chunk,
                        "source": Path(file_path).name,
                        "chunk_index": i
                    }
                })
            except Exception as e:
                logger.error(f"Failed to embed chunk {i}: {str(e)}")
                continue
        
        if vectors:
            # Upload to Pinecone
            index.upsert(vectors=vectors)
            logger.info(f"Successfully indexed {len(vectors)} vectors to Pinecone")
            return True
        else:
            logger.warning("No vectors created for indexing")
            return False
            
    except ImportError:
        logger.error("pdfplumber not installed")
        return False
    except Exception as e:
        logger.error(f"PDF indexing error: {str(e)}", exc_info=True)
        return False


def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list:
    """
    Split text into overlapping chunks
    """
    chunks = []
    sentences = text.split(".")
    
    current_chunk = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        
        # Add period back
        sentence_with_period = sentence + "."
        
        if len(current_chunk) + len(sentence_with_period) < chunk_size:
            current_chunk += " " + sentence_with_period
        else:
            if current_chunk.strip():
                chunks.append(current_chunk.strip())
            
            # Start new chunk with overlap
            words = current_chunk.split()
            overlap_words = words[-int(len(words) * 0.2):]  # 20% overlap
            current_chunk = " ".join(overlap_words) + " " + sentence_with_period
    
    # Add last chunk
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    # Filter out short chunks
    chunks = [c for c in chunks if len(c.strip()) > 50]
    
    logger.debug(f"Created {len(chunks)} chunks from text")
    return chunks
