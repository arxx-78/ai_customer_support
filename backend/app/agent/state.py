from typing import TypedDict, Annotated, List
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    # Messages list (ithu automatic-ah add aagum)
    messages: Annotated[List[BaseMessage], add_messages]
    # Customer ID (JWT la irundhu edukkom)
    customer_id: int
    # Intent (AI enna category nu decide pannum)
    intent: str