from datetime import datetime
from pydantic import BaseModel
from typing import Optional

class Room(BaseModel):
    id: str
    companion_id: str
    user_id: str
    status: str = "active"
    created_at: datetime
    expires_at: datetime