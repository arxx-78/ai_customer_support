import logging
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from app.agent.state import AgentState
from app.agent.prompts import SYSTEM_PROMPT
from app.config import settings
from app.tools.customer_tools import (
    get_latest_invoice, 
    get_customer_billing, 
    get_customer_details, 
    get_customer_details_by_name,
    get_unpaid_invoices_count,  # <-- Puthu tools add panniruken
    get_invoice_report,
    send_email_alert,
    send_sms_alert
)

logger = logging.getLogger(__name__)

FALLBACK_MODELS = [
    "openai/gpt-oss-120b",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
    "gemma2-9b-it"
]

# Ellaa tools-ayum inga list pannunga
TOOLS = [
    get_latest_invoice, 
    get_customer_billing, 
    get_customer_details, 
    get_customer_details_by_name,
    get_unpaid_invoices_count,
    get_invoice_report,
    send_email_alert,
    send_sms_alert
]

def agent_node(state: AgentState):
    messages = state["messages"]
    customer_id = state["customer_id"]
    system_prompt = SYSTEM_PROMPT.format(customer_id=customer_id)

    chat_history = []
    for msg in messages[:-1]:
        if isinstance(msg, HumanMessage):
            chat_history.append(("human", msg.content))
        elif isinstance(msg, AIMessage):
            chat_history.append(("ai", msg.content))

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}")
    ])

    answer = None

    for model_name in FALLBACK_MODELS:
        try:
            logger.info(f"Trying model: {model_name}")
            llm = ChatGroq(
                api_key=settings.GROQ_API_KEY,
                model=model_name,
                temperature=0
            )
            
            llm_with_tools = llm.bind_tools(TOOLS)
            
            ai_msg = llm_with_tools.invoke(prompt.format_messages(
                chat_history=chat_history,
                input=messages[-1].content
            ))

            if ai_msg.tool_calls:
                logger.info(f"AI calling tools: {ai_msg.tool_calls}")
                tool_messages = []
                for tool_call in ai_msg.tool_calls:
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    
                    for t in TOOLS:
                        if t.name == tool_name:
                            # Arguements-a handle pandrom
                            if "customer_name" in tool_args:
                                tool_result = t.invoke({"customer_name": tool_args["customer_name"]})
                            elif "status" in tool_args:
                                tool_result = t.invoke({"status": tool_args["status"]})
                            elif "email" in tool_args:
                                tool_result = t.invoke({"customer_name": tool_args.get("customer_name", ""), "email": tool_args["email"]})
                            elif "phone" in tool_args:
                                tool_result = t.invoke({"customer_name": tool_args.get("customer_name", ""), "phone": tool_args["phone"]})
                            else:
                                if "customer_id" not in tool_args:
                                    tool_args["customer_id"] = customer_id
                                tool_result = t.invoke(tool_args)
                            
                            tool_messages.append(
                                SystemMessage(content=f"Tool {tool_name} returned: {tool_result}")
                            )
                            break
                
                final_messages = prompt.format_messages(
                    chat_history=chat_history,
                    input=messages[-1].content
                ) + [ai_msg] + tool_messages
                
                final_response = llm.invoke(final_messages)
                answer = final_response.content
            else:
                answer = ai_msg.content

            break

        except Exception as e:
            logger.warning(f"Model {model_name} failed: {e}")
            continue

    if not answer:
        answer = "Sorry, my AI brain is having trouble right now. Please try again later."

    return {"messages": [AIMessage(content=answer)]}