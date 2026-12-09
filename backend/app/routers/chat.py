from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ..config import get_settings
from ..models import ChatRequest
from ..rate_limit import rate_limit_by_user
from ..services.ai import stream_gemini

settings = get_settings()
router = APIRouter(
    prefix="/api",
    tags=["chat"],
    dependencies=[Depends(rate_limit_by_user(
        "chat",
        settings.chat_rate_limit_per_minute,
        60,
    ))],
)


@router.post("/chat")
async def chat(
    request: ChatRequest,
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
