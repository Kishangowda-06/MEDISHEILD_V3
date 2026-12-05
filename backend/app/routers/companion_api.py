from fastapi import APIRouter

from .. import companion
from ..schemas import CompanionIn

router = APIRouter(prefix="/api/companion", tags=["companion"])


@router.post("/chat")
def chat(body: CompanionIn):
    """No patient data is sent or stored here: it only explains terms and answers app-usage questions."""
    return companion.reply(body.message, body.lang)
