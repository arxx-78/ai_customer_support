import logging
import re
import time
from functools import lru_cache
from groq import AuthenticationError as GroqAuthError
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agent.state import AgentState
from app.agent.prompts import SYSTEM_PROMPT
from app.config import settings
from app.tools.customer_tools import (
    TOOLS,
    get_all_customers_list,
    get_customer_billing,
    get_customer_details,
    get_customer_details_by_name,
    get_customer_invoices,
    get_invoice_report,
    get_latest_invoice,
    get_unpaid_invoices_count,
    lookup_customer_by_id_markdown,
)

logger = logging.getLogger(__name__)

FALLBACK_MODELS = [
    ("openai/gpt-oss-120b", {"reasoning_effort": "low"}),
    ("openai/gpt-oss-20b", {"reasoning_effort": "low"}),
    ("qwen/qwen3.8-27b", {}),
]

# Self-contained formatted tools that can return directly without a redundant LLM re-typing pass
DIRECT_RETURN_TOOLS = {
    "get_invoice_report",
    "get_all_customers_list",
    "get_customer_invoices",
    "get_latest_invoice",
    "get_unpaid_invoices_count",
    "get_customer_details_by_name",
    "get_customer_details",
    "get_customer_billing",
    "record_invoice_payment",
}

ACTION_KEYWORDS = ("email", "sms", "alert", "send", "ticket", "create", "notify")
_GROQ_AUTH_COOLDOWN: dict[str, float] = {}


@lru_cache(maxsize=6)
def _get_cached_llms(model_name: str, reasoning_effort: str = ""):
    """Reuse ChatGroq client & tool-bound runnable across requests for low-latency keep-alive."""
    extra = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}
    llm = ChatGroq(
        api_key=settings.GROQ_API_KEY,
        model=model_name,
        temperature=0,
        timeout=20,
        max_retries=1,
        **extra,
    )
    return llm, llm.bind_tools(TOOLS, tool_choice="auto")


def _try_fast_path(user_text: str, customer_id: int) -> str | None:
    """Resolve common deterministic DB queries immediately without an LLM round-trip."""
    text = re.sub(r"\s+", " ", (user_text or "").strip().lower())
    if not text or any(kw in text for kw in ACTION_KEYWORDS):
        return None
    if any(k in text for k in ("offset", "next page", "page 2", "limit")):
        return None

    # Unpaid / paid / overdue counts
    if re.search(r"\b(how many|count|total)\b.*\b(unpaid|non[- ]?paid|overdue)\b", text) or text in {
        "unpaid count",
        "unpaid invoices count",
    }:
        return get_unpaid_invoices_count.invoke({})

    # Unpaid / non-paid / overdue / paid / all customer invoice lists
    if re.search(r"\b(non[- ]?paid|unpaid)\b.*\b(list|details|customers?|invoices?)\b", text) or text in {
        "non paid",
        "non-paid",
        "unpaid",
        "unpaid list",
        "non paid list",
    }:
        return get_invoice_report.invoke({"status": "Unpaid"})

    if re.search(r"\boverdue\b.*\b(list|details|customers?|invoices?)\b", text):
        return get_invoice_report.invoke({"status": "Overdue"})

    if re.search(r"\bpartially paid\b.*\b(list|details|customers?|invoices?)\b", text):
        return get_invoice_report.invoke({"status": "Partially Paid"})

    if re.search(r"\bpaid\b.*\b(list|details|customers?|invoices?)\b", text) and "unpaid" not in text and "non" not in text:
        return get_invoice_report.invoke({"status": "Paid"})

    if re.search(r"\b(all customer details|all customers?|customer list|list all customers?|my all customer details)\b", text):
        return get_all_customers_list.invoke({})

    if re.search(r"\b(show|get|view|list)\b.*\b(my all invoices|all my invoices|my invoices)\b", text) or text in {
        "my invoices",
        "show my all invoices",
        "show all my invoices",
    }:
        return get_customer_invoices.invoke({"customer_id": customer_id})

    if re.search(r"\b(all customer invoices|all 1000 invoices|show all invoices)\b", text):
        return get_invoice_report.invoke({"status": "All"})

    if re.search(r"\b(my latest invoice|latest invoice)\b", text):
        return get_latest_invoice.invoke({"customer_id": customer_id})

    if re.search(r"\b(my billing|billing details|billing history)\b", text):
        return get_customer_billing.invoke({"customer_id": customer_id})

    if re.search(r"\b(my profile|my details|my account)\b", text):
        return lookup_customer_by_id_markdown(customer_id, customer_id)

    # Explicit numeric Customer ID queries (e.g. "1003", "1003 customer details", "customer 1003", "customer id 1003")
    id_match = (
        re.fullmatch(r"#?(\d{1,7})", text)
        or re.search(r"\b(?:customer(?:\s*id)?|id|user|client)\s*#?\s*(\d{1,7})\b", text)
        or re.search(r"\b(\d{1,7})\s+(?:customer(?:\s+details)?|details|profile|info|invoices?|account|status)\b", text)
        or re.match(r"^(?:show|get|find|lookup|check|view)\s+#?(\d{1,7})$", text)
    )
    if id_match:
        return lookup_customer_by_id_markdown(int(id_match.group(1)), customer_id)

    name_match = re.match(r"^(?:find|search|lookup|get|show)\s+(?:customer|user|client)?\s*(?:details\s+(?:for|of)\s+)?([a-z][a-z\s]{1,40})$", text)
    if name_match:
        candidate = name_match.group(1).strip()
        if candidate not in {"all", "customers", "invoices", "unpaid", "paid", "overdue", "my", "billing"}:
            return get_customer_details_by_name.invoke({"customer_name": candidate})

    return None


def _local_fallback_reply(user_text: str, customer_id: int) -> str | None:
    """Provide a helpful local DB/support response if external LLM APIs are unavailable."""
    text = re.sub(r"\s+", " ", (user_text or "").strip().lower())
    if not text:
        return None

    if text in {"hi", "hello", "hey", "help", "hii", "hlo"} or "what can you do" in text:
        return (
            "Hello! I'm **Customer Support Assist**. I can help right away with:\n"
            "- **Customer lookup**: enter any Customer ID (e.g., `1003 customer details`) or name (`show customer Amy Hopkins`)\n"
            "- **All customer details**: type `all customer details`\n"
            "- **Invoices & billing**: type `latest invoice`, `my invoices`, `non paid list`, or `how many unpaid invoices?`\n"
            "- **Human support**: click **Talk to Human** at the top right to create a priority ticket."
        )

    if any(w in text for w in ("invoice", "bill", "payment", "due", "paid", "unpaid")):
        return get_customer_invoices.invoke({"customer_id": customer_id})

    if any(w in text for w in ("detail", "profile", "account", "status", "email", "phone", "mobile")):
        return lookup_customer_by_id_markdown(customer_id, customer_id)

    # Check if user typed a bare customer name (e.g. "Amy Hopkins")
    if re.fullmatch(r"[a-z][a-z\s]{1,35}", text):
        return get_customer_details_by_name.invoke({"customer_name": text})

    return None


def _invoke_tool(tool_obj, raw_args: dict, customer_id) -> str:
    """Safely filter and invoke a LangChain tool with schema-aware arguments."""
    args = dict(raw_args) if isinstance(raw_args, dict) else {}
    schema = getattr(tool_obj, "args_schema", None)
    accepted_fields = set(schema.model_fields.keys()) if schema and hasattr(schema, "model_fields") else set(args.keys())

    if "customer_id" in accepted_fields:
        if "customer_id" not in args or args["customer_id"] is None:
            args["customer_id"] = customer_id
        else:
            try:
                args["customer_id"] = int(args["customer_id"])
            except (ValueError, TypeError):
                args["customer_id"] = customer_id

    filtered_args = {k: v for k, v in args.items() if k in accepted_fields}
    try:
        return str(tool_obj.invoke(filtered_args))
    except Exception as exc:
        logger.warning(f"Tool {tool_obj.name} execution failed: {exc}")
        return f"Tool {tool_obj.name} failed: {exc}"


def _should_return_tool_directly(user_text: str, tool_calls: list) -> bool:
    """Return formatted DB tables/reports directly when no follow-up action is requested."""
    if len(tool_calls) != 1:
        return False
    tool_name = tool_calls[0].get("name", "")
    if tool_name not in DIRECT_RETURN_TOOLS:
        return False
    lowered = (user_text or "").lower()
    return not any(kw in lowered for kw in ACTION_KEYWORDS)


@lru_cache(maxsize=1)
def _get_gemini_client():
    from google import genai
    return genai.Client(api_key=settings.GEMINI_API_KEY, http_options={"timeout": 15000})


def _invoke_gemini_fallback(system_prompt: str, messages: list, customer_id) -> str | None:
    """Fallback to Gemini when Groq is unavailable or unauthorized."""
    if not settings.GEMINI_API_KEY:
        return None
    try:
        from google.genai import types

        client = _get_gemini_client()
        fn_decls = []
        tool_map = {t.name: t for t in TOOLS}

        for t in TOOLS:
            schema = getattr(t, "args_schema", None)
            props = {}
            required = []
            if schema and hasattr(schema, "model_fields"):
                for fname, field in schema.model_fields.items():
                    ann = field.annotation
                    ftype = "INTEGER" if ann is int else "STRING"
                    props[fname] = types.Schema(
                        type=ftype,
                        description=field.description or fname,
                    )
                    if field.is_required():
                        required.append(fname)
            fn_decls.append(
                types.FunctionDeclaration(
                    name=t.name,
                    description=t.description or t.name,
                    parameters=types.Schema(type="OBJECT", properties=props, required=required),
                )
            )

        contents = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                contents.append(types.Content(role="user", parts=[types.Part.from_text(text=msg.content)]))
            elif isinstance(msg, AIMessage) and msg.content:
                contents.append(types.Content(role="model", parts=[types.Part.from_text(text=msg.content)]))

        for gemini_model in ("gemini-3.1-flash-lite", "gemma-4-26b-a4b-it", "gemma-4-31b-it"):
            try:
                use_tools = gemini_model.startswith("gemini-")
                config = types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0,
                    **({"tools": [types.Tool(function_declarations=fn_decls)]} if use_tools else {}),
                )
                resp = client.models.generate_content(
                    model=gemini_model,
                    contents=contents,
                    config=config,
                )

                if resp.function_calls:
                    fn_call = resp.function_calls[0]
                    t_name = fn_call.name
                    t_args = dict(fn_call.args) if fn_call.args else {}
                    tool_obj = tool_map.get(t_name)
                    if tool_obj is None:
                        continue
                    tool_result = _invoke_tool(tool_obj, t_args, customer_id)
                    if t_name in DIRECT_RETURN_TOOLS:
                        return tool_result

                    contents.append(resp.candidates[0].content)
                    contents.append(
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_function_response(
                                    name=t_name,
                                    response={"result": tool_result},
                                )
                            ],
                        )
                    )
                    final_resp = client.models.generate_content(
                        model=gemini_model,
                        contents=contents,
                        config=types.GenerateContentConfig(system_instruction=system_prompt, temperature=0),
                    )
                    if final_resp.text:
                        return final_resp.text

                if resp.text:
                    return resp.text
            except Exception as model_exc:
                logger.warning(f"Gemini fallback model {gemini_model} failed: {model_exc}")
                continue
        return None
    except Exception as exc:
        logger.warning(f"Gemini fallback failed: {exc}")
        return None


def agent_node(state: AgentState):
    messages = state["messages"]

    try:
        customer_id = int(state["customer_id"])
    except (ValueError, TypeError):
        customer_id = state["customer_id"]

    latest_user_text = ""
    for msg in messages:
        if isinstance(msg, HumanMessage):
            latest_user_text = msg.content

    if isinstance(customer_id, int):
        fast_answer = _try_fast_path(latest_user_text, customer_id)
        if fast_answer is not None:
            return {"messages": [AIMessage(content=fast_answer)], "next": "END"}

    system_prompt = SYSTEM_PROMPT.format(customer_id=customer_id)
    conversation_messages = [SystemMessage(content=system_prompt)]
    for msg in messages:
        if isinstance(msg, (HumanMessage, AIMessage, SystemMessage, ToolMessage)):
            conversation_messages.append(msg)

    tool_map = {t.name: t for t in TOOLS}
    answer = None

    skip_groq = time.monotonic() < _GROQ_AUTH_COOLDOWN.get(settings.GROQ_API_KEY, 0.0)
    if not skip_groq:
        for model_name, model_opts in FALLBACK_MODELS:
            try:
                logger.info(f"Trying model: {model_name}")
                llm, llm_with_tools = _get_cached_llms(
                    model_name, model_opts.get("reasoning_effort", "")
                )
                working_messages = list(conversation_messages)
                model_answer = None

                for _ in range(3):
                    ai_msg = llm_with_tools.invoke(working_messages)
                    working_messages.append(ai_msg)

                    if not ai_msg.tool_calls:
                        model_answer = ai_msg.content
                        break

                    logger.info(f"AI calling tools: {ai_msg.tool_calls}")
                    tool_outputs = []
                    for idx, tool_call in enumerate(ai_msg.tool_calls):
                        tool_name = tool_call.get("name", "")
                        tool_args = tool_call.get("args") or {}
                        tool_call_id = tool_call.get("id") or f"call_{idx}"

                        tool_obj = tool_map.get(tool_name)
                        if tool_obj is None:
                            tool_result = f"Unknown tool: {tool_name}"
                        else:
                            tool_result = _invoke_tool(tool_obj, tool_args, customer_id)

                        tool_outputs.append(tool_result)
                        working_messages.append(
                            ToolMessage(content=tool_result, tool_call_id=tool_call_id, name=tool_name)
                        )

                    if _should_return_tool_directly(latest_user_text, ai_msg.tool_calls):
                        model_answer = tool_outputs[0]
                        break
                else:
                    final_response = llm.invoke(working_messages)
                    model_answer = final_response.content

                answer = model_answer

                if answer:
                    break

            except GroqAuthError as e:
                logger.warning(f"Groq authentication failed ({e}); skipping remaining Groq models.")
                _GROQ_AUTH_COOLDOWN[settings.GROQ_API_KEY] = time.monotonic() + 300.0
                break
            except Exception as e:
                logger.warning(f"Model {model_name} failed: {e}")
                continue

    if not answer:
        answer = _invoke_gemini_fallback(system_prompt, messages, customer_id)

    if not answer and isinstance(customer_id, int):
        answer = _local_fallback_reply(latest_user_text, customer_id)

    if not answer:
        answer = "Sorry, my AI brain is having trouble right now. Please try again later."

    return {"messages": [AIMessage(content=answer)], "next": "END"}