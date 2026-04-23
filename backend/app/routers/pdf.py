"""
PDF upload and RAG indexing endpoints
"""
from fastapi import APIRouter, File, UploadFile, HTTPException, Depends
from sqlalchemy.orm import Session
from app.database import get_db
import os
import shutil
import logging

# Setup logging
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pdf", tags=["pdf"])

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads", "pdfs")


@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Upload PDF and automatically index it for RAG
    Saves file locally and triggers Pinecone indexing
    """
    try:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        
        logger.info(f"Uploading PDF: {file.filename}")
        
        # Validate file
        if not file.filename.endswith('.pdf'):
            logger.warning(f"Invalid file extension: {file.filename}")
            raise HTTPException(status_code=400, detail="Only PDF files are allowed")
        
        # Save uploaded file
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        logger.info(f"PDF saved to: {file_path}")
        
        # Trigger reindexing to Pinecone
        try:
            from app.rag.pinecone_query import index_documents_from_file
            
            logger.info(f"Starting Pinecone indexing for: {file.filename}")
            success = index_documents_from_file(file_path)
            
            if success:
                logger.info(f"Successfully indexed PDF: {file.filename}")
                return {
                    "status": "success",
                    "message": f"PDF '{file.filename}' uploaded and indexed successfully",
                    "filename": file.filename
                }
            else:
                logger.warning(f"Indexing returned False for: {file.filename}")
                return {
                    "status": "partial_success",
                    "message": f"PDF uploaded but indexing had issues. Check logs.",
                    "filename": file.filename
                }
        except Exception as e:
            logger.error(f"Indexing error: {str(e)}", exc_info=True)
            return {
                "status": "partial_success",
                "message": f"PDF uploaded but indexing failed: {str(e)}",
                "filename": file.filename
            }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("/list")
async def list_pdfs(db: Session = Depends(get_db)):
    """
    List all uploaded PDFs
    """
    try:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        files = os.listdir(UPLOAD_DIR)
        pdf_files = [f for f in files if f.endswith(".pdf")]
        logger.info(f"Listed {len(pdf_files)} PDFs")
        return {"pdfs": pdf_files}
    except Exception as e:
        logger.error(f"Error listing PDFs: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error listing PDFs: {str(e)}")


@router.delete("/delete/{filename}")
async def delete_pdf(filename: str, db: Session = Depends(get_db)):
    """
    Delete a PDF file
    Note: Vectors in Pinecone are not deleted (would need manual cleanup)
    """
    try:
        file_path = os.path.join(UPLOAD_DIR, filename)
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"Deleted PDF file: {filename}")
            return {
                "status": "deleted",
                "filename": filename,
                "note": "File deleted but Pinecone vectors remain (use Pinecone dashboard to delete)"
            }
        else:
            logger.warning(f"PDF not found: {filename}")
            raise HTTPException(status_code=404, detail="PDF not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting PDF: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error deleting PDF: {str(e)}")
