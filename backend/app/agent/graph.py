import os
from dotenv import load_dotenv

# --- MUKKIYAM: .env file la irundhu variables ah load pannunga ---
load_dotenv()

from langgraph.graph import StateGraph, END
from app.agent.state import AgentState
from app.agent.nodes import agent_node

# --- Build Graph ---

def build_graph():
    workflow = StateGraph(AgentState)
    
    # Namma "agent" node-a unga puthu agent_node (tools voda) kooda set pandrom
    workflow.add_node("agent", agent_node)
    
    # Entry point-a direct-ah "agent" node-ah set pandrom
    workflow.set_entry_point("agent")
    
    # Agent mudinjadhum, graph-a end pannum
    workflow.add_edge("agent", END)
    
    return workflow.compile()

app_graph = build_graph()