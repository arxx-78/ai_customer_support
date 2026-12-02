from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from langchain_core.messages import HumanMessage
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.database.models import Customer
from app.services.authentication import get_current_user
from app.agent.graph import app_graph

router = APIRouter(prefix="/api/chat", tags=["AI Chat"])

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str

@router.post("", response_model=ChatResponse)
def chat_with_agent(request: ChatRequest, current_user: Customer = Depends(get_current_user), db: Session = Depends(get_db)):
    """Chat with the AI Agent."""
    try:
        initial_state = {
            "messages": [HumanMessage(content=request.message)],
            "customer_id": current_user.customer_id,
            "intent": ""
        }
        
        result = app_graph.invoke(initial_state)
        final_message = result["messages"][-1]
        
        return {"response": final_message.content}
    except Exception as e:
        # Ithu error-a terminal-la print pannum
        print(f"CHAT ERROR: {str(e)}") 
        raise HTTPException(status_code=500, detail=str(e))