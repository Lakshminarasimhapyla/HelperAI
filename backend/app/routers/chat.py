from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
import httpx

from ..config import get_settings
from ..models import ChatRequest
from ..auth import get_current_user
from ..services.ai import stream_groq, stream_mock, stream_ollama

router = APIRouter(prefix="/api", tags=["chat"])


@router.get("/models")
async def models(_user: dict = Depends(get_current_user)):
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{settings.ollama_url.rstrip('/')}/api/tags")
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail=f"Ollama is unavailable: {error}") from error


@router.post("/chat")
async def chat(
    request: ChatRequest,
    _user: dict = Depends(get_current_user),
):
    try:
        if request.provider == "groq":
            stream = stream_groq(request)
        elif request.provider == "mock":
            stream = stream_mock(request)
        else:
            stream = stream_ollama(request)
        return StreamingResponse(stream, media_type="text/event-stream")
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
