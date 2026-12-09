from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ..config import get_settings
from ..models import ChatRequest
from ..auth import get_current_user
from ..services.ai import stream_gemini

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat")
async def chat(
    request: ChatRequest,
    _user: dict = Depends(get_current_user),
):
    try:
        if not get_settings().gemini_api_key:
            raise HTTPException(
                status_code=503,
                detail="Gemini is not configured on the server.",
            )
        stream = stream_gemini(request)
        return StreamingResponse(stream, media_type="text/event-stream")
    except HTTPException:
        raise
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
