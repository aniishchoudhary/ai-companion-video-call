from fastapi import FastAPI, WebSocket, HTTPException, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import json
import httpx
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store for active rooms (would use Redis in production)
active_rooms = {}

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Dict[str, WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, room_id: str, user_id: str):
        await websocket.accept()
        if room_id not in self.active_connections:
            self.active_connections[room_id] = {}
        self.active_connections[room_id][user_id] = websocket
    
    def disconnect(self, room_id: str, user_id: str):
        if room_id in self.active_connections:
            if user_id in self.active_connections[room_id]:
                del self.active_connections[room_id][user_id]
            if not self.active_connections[room_id]:
                del self.active_connections[room_id]
    
    async def broadcast_to_room(self, room_id: str, message: dict, exclude_user_id: Optional[str] = None):
        if room_id in self.active_connections:
            for user_id, connection in self.active_connections[room_id].items():
                if exclude_user_id != user_id:
                    await connection.send_text(json.dumps(message))

manager = ConnectionManager()

# API Routes
@app.post("/api/video/rooms")
async def create_room(companion_id: str, user_id: str):
    room_id = str(uuid.uuid4())
    expires_at = datetime.now() + timedelta(hours=1)
    
    active_rooms[room_id] = {
        "companion_id": companion_id,
        "user_id": user_id,
        "status": "active",
        "created_at": datetime.now(),
        "expires_at": expires_at,
    }
    
    return {
        "roomId": room_id,
        "companionId": companion_id,
        "userId": user_id,
        "expiresAt": expires_at.isoformat()
    }

@app.get("/api/video/rooms/{room_id}")
async def get_room(room_id: str):
    if room_id not in active_rooms:
        raise HTTPException(status_code=404, detail="Room not found")
    
    if active_rooms[room_id]["expires_at"] < datetime.now():
        active_rooms[room_id]["status"] = "expired"
        raise HTTPException(status_code=410, detail="Room has expired")
    
    return {"roomId": room_id, "status": active_rooms[room_id]["status"]}

@app.get("/api/webrtc/config")
async def get_webrtc_config():
    # In production, you'd integrate with a TURN service provider
    return {
        "iceServers": [
            {"urls": ["stun:stun.l.google.com:19302"]},
            # Example Twilio TURN server configuration (would need real credentials)
            {
                "urls": "turn:global.turn.twilio.com:3478",
                "username": "example_username",
                "credential": "example_credential"
            }
        ]
    }

@app.get("/api/companions")
async def get_companions():
    # Proxy request to the external API
    async with httpx.AsyncClient() as client:
        response = await client.get("https://persona-fetcher-api.up.railway.app/personas")
        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail="Failed to fetch companions")
        return response.json()

# WebSocket endpoint for signaling
@app.websocket("/signal")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    room_id = None
    user_id = None
    
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            event_type = message.get("type")
            
            if event_type == "join":
                room_id = message.get("roomId")
                user_id = message.get("userId")
                await manager.connect(websocket, room_id, user_id)
                await manager.broadcast_to_room(room_id, {
                    "type": "user-joined",
                    "userId": user_id
                }, exclude_user_id=user_id)
            
            elif event_type in ["offer", "answer", "candidate"]:
                room_id = message.get("roomId")
                from_user = message.get("from")
                # Forward the signaling message to other participants in the room
                await manager.broadcast_to_room(room_id, message, exclude_user_id=from_user)
            
            elif event_type == "leave":
                room_id = message.get("roomId")
                user_id = message.get("userId")
                await manager.broadcast_to_room(room_id, {
                    "type": "user-left",
                    "userId": user_id
                }, exclude_user_id=user_id)
                manager.disconnect(room_id, user_id)
                
            elif event_type == "end":
                room_id = message.get("roomId")
                reason = message.get("reason", "Call ended")
                await manager.broadcast_to_room(room_id, {
                    "type": "call-ended",
                    "reason": reason
                })
                # Clean up room connections
                if room_id in manager.active_connections:
                    del manager.active_connections[room_id]
                if room_id in active_rooms:
                    active_rooms[room_id]["status"] = "ended"
    
    except WebSocketDisconnect:
        if room_id and user_id:
            manager.disconnect(room_id, user_id)
            await manager.broadcast_to_room(room_id, {
                "type": "user-left",
                "userId": user_id
            })

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)