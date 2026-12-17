import logging
import uuid
from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from app.database.connection import SessionLocal, engine as default_engine, get_db
from app.database.models import Conversation, ConversationMessage, Customer
from app.services.authentication import get_current_user
from app.agent.graph import app_graph

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["AI Chat"])

# Fast in-memory hot cache for active threads: thread_id -> (customer_id, [(sender, text), ...])
_THREAD_CACHE: dict[str, tuple[int, list[tuple[str, str]]]] = {}


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    thread_id: Optional[str] = None

    @field_validator("message")
    @classmethod
    def validate_non_empty_message(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty")
        return cleaned


class ChatResponse(BaseModel):
    response: str
    thread_id: str


class ChatMessageOut(BaseModel):
    sender: str
    message: str


def _compact_history_text(text: str, max_len: int = 2500) -> str:
    """Keep historical AI answers readable for follow-up context without blowing token limits."""
    if len(text) <= max_len:
        return text
    return text[:max_len] + "\n...[truncated previous table]"


def _persist_turn(
    session_factory,
    customer_id: int,
    thread_id: str,
    user_msg: str,
    ai_msg: str,
) -> None:
    """Persist conversation and messages cleanly with stale-connection retry."""
    for attempt in range(2):
        db = session_factory()
        try:
            convo = (
                db.query(Conversation)
                .filter(
                    Conversation.thread_id == thread_id,
                    Conversation.customer_id == customer_id,
                )
                .first()
            )
            if convo is None:
                convo = Conversation(customer_id=customer_id, thread_id=thread_id)
                db.add(convo)
                db.flush()
            db.add_all(
                [
                    ConversationMessage(conversation_id=convo.conversation_id, sender="user", message=user_msg),
                    ConversationMessage(conversation_id=convo.conversation_id, sender="ai", message=ai_msg),
                ]
            )
            db.commit()
            return
        except OperationalError as exc:
            db.rollback()
            if attempt == 0 and session_factory is SessionLocal:
                default_engine.dispose()
                continue
            logger.warning(f"Background chat persistence skipped due to DB error: {exc}")
            return
        except Exception as exc:
            db.rollback()
            logger.warning(f"Background chat persistence error: {exc}")
            return
        finally:
            db.close()


@router.get("/history", response_model=List[ChatMessageOut])
def get_chat_history(
    thread_id: str,
    current_user: Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch stored conversation messages for an owned thread_id."""
    convo = (
        db.query(Conversation)
        .filter(
            Conversation.thread_id == thread_id,
            Conversation.customer_id == current_user.customer_id,
        )
        .first()
    )
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found")

    rows = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == convo.conversation_id)
        .order_by(ConversationMessage.message_id.asc())
        .all()
    )
    return [{"sender": r.sender, "message": r.message} for r in rows]


@router.post("", response_model=ChatResponse)
def chat_with_agent(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    current_user: Customer = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Chat with the AI Agent with fast in-memory hot context + non-blocking DB persistence."""
    customer_id = current_user.customer_id
    is_prod_db = db.get_bind() is default_engine
    try:
        history_messages = []
        cached_turns: list[tuple[str, str]] = []

        if request.thread_id:
            thread_id = request.thread_id
            cached = _THREAD_CACHE.get(thread_id) if is_prod_db else None
            if cached is not None:
                owner_id, cached_turns = cached
                if owner_id != customer_id:
                    raise HTTPException(status_code=404, detail="Conversation thread not found")
            else:
                convo = (
                    db.query(Conversation)
                    .filter(
                        Conversation.thread_id == thread_id,
                        Conversation.customer_id == customer_id,
                    )
                    .first()
                )
                if not convo:
                    raise HTTPException(status_code=404, detail="Conversation thread not found")
                prior_rows = (
                    db.query(ConversationMessage)
                    .filter(ConversationMessage.conversation_id == convo.conversation_id)
                    .order_by(ConversationMessage.message_id.desc())
                    .limit(6)
                    .all()
                )
                cached_turns = [(row.sender, row.message) for row in reversed(prior_rows)]

            for sender, msg_text in cached_turns[-6:]:
                if sender == "user":
                    history_messages.append(HumanMessage(content=msg_text))
                else:
                    history_messages.append(AIMessage(content=_compact_history_text(msg_text)))
        else:
            thread_id = str(uuid.uuid4())

        db.close()

        initial_state = {
            "messages": history_messages + [HumanMessage(content=request.message)],
            "customer_id": customer_id,
            "intent": "",
        }

        result = app_graph.invoke(initial_state)
        reply_text = result["messages"][-1].content

        if is_prod_db:
            updated_turns = (cached_turns + [("user", request.message), ("ai", reply_text)])[-6:]
            _THREAD_CACHE[thread_id] = (customer_id, updated_turns)
            background_tasks.add_task(
                _persist_turn,
                SessionLocal,
                customer_id,
                thread_id,
                request.message,
                reply_text,
            )
        else:
            convo = (
                db.query(Conversation)
                .filter(
                    Conversation.thread_id == thread_id,
                    Conversation.customer_id == customer_id,
                )
                .first()
            )
            if convo is None:
                convo = Conversation(customer_id=customer_id, thread_id=thread_id)
                db.add(convo)
                db.flush()
            db.add_all(
                [
                    ConversationMessage(conversation_id=convo.conversation_id, sender="user", message=request.message),
                    ConversationMessage(conversation_id=convo.conversation_id, sender="ai", message=reply_text),
                ]
            )
            db.commit()

        return {"response": reply_text, "thread_id": thread_id}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"CHAT ERROR: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))