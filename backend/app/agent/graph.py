from langgraph.graph import StateGraph, END
from app.agent.state import AgentState
from app.agent.nodes import agent_node

def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    
    # Graph-oda entry point-a "agent" node-ah set pandrom
    workflow.set_entry_point("agent")
    
    # Agent mudinjadhum, graph-a end pannum
    workflow.add_edge("agent", END)
    
    return workflow.compile()

app_graph = build_graph()