from fastapi import APIRouter, HTTPException
from datetime import datetime, timedelta
import uuid
from ..models.room import Room

router = APIRouter()

# In-memory store for active rooms (would use Redis in production)
active_rooms = {}

@router.post("/video/rooms")
async def create_room(companion_id: str, user_id: str):
    room_id = str(uuid.uuid4())
    expires_at = datetime.now() + timedelta(hours=1)
    
    active_rooms[room_id] = Room(
        id=room_id,
        companion_id=companion_id,
        user_id=user_id,
        status="active",
        created_at=datetime.now(),
        expires_at=expires_at
    )
    
    return {
        "roomId": room_id,
        "companionId": companion_id,
        "userId": user_id,
        "expiresAt": expires_at.isoformat()
    }

@router.get("/video/rooms/{room_id}")
async def get_room(room_id: str):
    if room_id not in active_rooms:
        raise HTTPException(status_code=404, detail="Room not found")
    
    if active_rooms[room_id].expires_at < datetime.now():
        active_rooms[room_id].status = "expired"
        raise HTTPException(status_code=410, detail="Room has expired")
    
    return {"roomId": room_id, "status": active_rooms[room_id].status}