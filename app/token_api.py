# app/token_api.py
import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from livekit.api import AccessToken, VideoGrants  # livekit-api package

app = FastAPI(title="Kebbi Token API")

class TokenRequest(BaseModel):
    room: str
    identity: str
    name: str | None = None
    # اختياري: صلاحيات
    can_publish: bool = True
    can_subscribe: bool = True
    can_publish_data: bool = True

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/token")
def create_token(req: TokenRequest):
    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")

    if not api_key or not api_secret:
        raise HTTPException(status_code=500, detail="Missing LIVEKIT_API_KEY/SECRET")

    grants = VideoGrants(
        room_join=True,
        room=req.room,
        can_publish=req.can_publish,
        can_subscribe=req.can_subscribe,
        can_publish_data=req.can_publish_data,
    )

    at = AccessToken(api_key, api_secret, identity=req.identity, name=req.name)
    at.with_grants(grants)

    return {
        "identity": req.identity,
        "room": req.room,
        "token": at.to_jwt(),
    }
