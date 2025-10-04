from fastapi import APIRouter
import os
from dotenv import load_dotenv

load_dotenv()

router = APIRouter()

@router.get("/webrtc/config")
async def get_webrtc_config():
    # Get TURN server credentials from environment variables or use defaults
    turn_server = os.getenv("TURN_SERVER_URL", "turn:global.turn.twilio.com:3478")
    turn_username = os.getenv("TURN_USERNAME", "example_username")
    turn_password = os.getenv("TURN_PASSWORD", "example_credential")
    
    return {
        "iceServers": [
            {"urls": ["stun:stun.l.google.com:19302"]},
            {
                "urls": turn_server,
                "username": turn_username,
                "credential": turn_password
            }
        ]
    }