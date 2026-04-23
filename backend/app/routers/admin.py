"""
Admin endpoints for logs, statistics, and management
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Farmer, CallHistory, ChatHistory
import logging

# Setup logging
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/farmers")
async def get_all_farmers(db: Session = Depends(get_db)):
    """
    Get all farmers
    """
    try:
        farmers = db.query(Farmer).all()
        logger.info(f"Retrieved {len(farmers)} farmers")
        return {
            "total": len(farmers),
            "farmers": [
                {
                    "id": f.id,
                    "phone": f.phone_number,
                    "name": f.name,
                    "village": f.village,
                    "district": f.district,
                    "state": f.state,
                    "land_acres": f.land_in_acres,
                    "crop": f.crop_type,
                    "current_question_id": f.current_question_id,
                    "confirmation": f.confirmation,
                    "created_at": f.created_at,
                }
                for f in farmers
            ],
        }
    except Exception as e:
        logger.error(f"Error fetching farmers: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/farmer/{farmer_id}")
async def get_farmer_detail(farmer_id: int, db: Session = Depends(get_db)):
    """
    Get detailed info about one farmer
    """
    try:
        farmer = db.query(Farmer).filter(Farmer.id == farmer_id).first()
        if not farmer:
            logger.warning(f"Farmer not found: {farmer_id}")
            raise HTTPException(status_code=404, detail="Farmer not found")

        # Get call history
        calls = db.query(CallHistory).filter(CallHistory.farmer_id == farmer_id).all()
        
        # Get all chat messages for this farmer
        chats = db.query(ChatHistory).filter(ChatHistory.farmer_id == farmer_id).all()
        
        logger.info(f"Retrieved farmer {farmer_id}: {calls.__len__()} calls, {chats.__len__()} messages")

        return {
        "farmer": {
            "id": farmer.id,
            "phone": farmer.phone_number,
            "name": farmer.name,
            "village": farmer.village,
            "district": farmer.district,
            "state": farmer.state,
            "land_acres": farmer.land_in_acres,
            "crop": farmer.crop_type,
            "problem": farmer.problem,
            "current_question_id": farmer.current_question_id,
            "confirmation": farmer.confirmation,
            "rag_answer": farmer.rag_answer,
        },
        "call_count": len(calls),
        "total_messages": len(chats),
        "calls": [
            {
                "id": c.id,
                "call_sid": c.call_sid,
                "date": c.date,
                "started_at": c.started_at,
                "ended_at": c.ended_at,
            }
            for c in calls
        ],
        "messages": [
            {
                "id": c.id,
                "sender": c.sender,
                "text": c.message_text,
                "type": c.message_type,
                "timestamp": c.timestamp,
            }
            for c in chats
        ],
    }
    except Exception as e:
        logger.error(f"Error fetching farmer detail: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/calls")
async def get_all_calls(db: Session = Depends(get_db)):
    """
    Get all call records
    """
    try:
        calls = db.query(CallHistory).all()
        logger.info(f"Retrieved {len(calls)} call records")
        return {
        "total": len(calls),
        "calls": [
            {
                "id": c.id,
                "farmer_id": c.farmer_id,
                "call_sid": c.call_sid,
                "date": c.date,
                "started_at": c.started_at,
                "ended_at": c.ended_at,
            }
            for c in calls
        ],
    }
    except Exception as e:
        logger.error(f"Error fetching calls: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/statistics")
async def get_statistics(db: Session = Depends(get_db)):
    """
    Get system statistics
    """
    try:
        total_farmers = db.query(Farmer).count()
        total_calls = db.query(CallHistory).count()
        total_messages = db.query(ChatHistory).count()
        
        logger.info(f"Statistics: {total_farmers} farmers, {total_calls} calls, {total_messages} messages")

        return {
            "total_farmers": total_farmers,
            "total_calls": total_calls,
            "total_messages": total_messages,
        }
    except Exception as e:
        logger.error(f"Error fetching statistics: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
