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
_GEMINI_AUTH_COOLDOWN: dict[str, float] = {}

_NON_NAME_WORDS = {
    "a", "about", "account", "am", "an", "and", "answer", "any", "are", "ask",
    "assistant", "back", "be", "billing", "bot", "but", "by", "can", "chat",
    "chatgpt", "check", "company", "could", "create", "customer", "customers",
    "dashboard", "data", "date", "detail", "details", "did", "do", "does",
    "doing", "done", "due", "else", "email", "explain", "for", "from", "get",
    "give", "go", "good", "have", "he", "hello", "help", "her", "here", "hey",
    "hi", "his", "how", "human", "i", "id", "if", "in", "info", "information",
    "invoice", "invoices", "is", "it", "its", "job", "just", "know", "last",
    "latest", "list", "look", "lookup", "make", "me", "meaning", "message",
    "method", "mobile", "mode", "more", "my", "name", "need", "new", "next",
    "no", "not", "now", "of", "ok", "okay", "on", "or", "our", "out", "page",
    "paid", "pay", "payment", "pending", "phone", "please", "previous",
    "profile", "query", "question", "react", "reply", "report", "right",
    "role", "say", "search", "send", "she", "show", "should", "sorry", "status",
    "summarize", "summary", "support", "tell", "thank", "thanks", "that", "the",
    "their", "them", "then", "there", "these", "they", "thing", "this", "those",
    "ticket", "to", "today", "total", "unpaid", "update", "us", "use", "user",
    "was", "we", "were", "what", "when", "where", "which", "who", "whom",
    "whose", "why", "will", "with", "work", "working", "would", "wt", "wht",
    "yes", "yesterday", "you", "your", "yourself",
}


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


def _extract_previous_ai_turns(messages: list) -> list[str]:
    """Return prior AI responses in chronological order (oldest -> newest)."""
    return [
        m.content
        for m in messages
        if isinstance(m, AIMessage) and isinstance(m.content, str) and m.content.strip()
    ]


def _parse_markdown_rows(ai_text: str) -> list[dict[str, str]]:
    """Extract Markdown table rows into dicts normalized by column header."""
    lines = [ln.strip() for ln in (ai_text or "").splitlines() if ln.strip().startswith("|")]
    if len(lines) < 3:
        return []
    headers = [re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_") for h in lines[0].strip("|").split("|")]
    rows: list[dict[str, str]] = []
    for ln in lines[2:]:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if len(cells) != len(headers) or all(set(c) <= {"-", ":"} for c in cells):
            continue
        rows.append(dict(zip(headers, cells)))
    return rows


def _format_row_summary(row: dict[str, str]) -> str:
    """Turn a parsed table row into a natural human-readable sentence."""
    cid = row.get("customer_id")
    name = row.get("customer_name") or row.get("name")
    inv = row.get("invoice_no") or row.get("latest_invoice")
    total = row.get("total_amount") or row.get("total")
    paid = row.get("paid_amount") or row.get("paid")
    status = row.get("status") or row.get("payment_status")
    mode = row.get("payment_method") or row.get("payment_mode")
    due = row.get("due_date")
    pay_date = row.get("paid_amount_date") or row.get("payment_date")
    email = row.get("email")
    phone = row.get("contact_details") or row.get("phone")

    parts = []
    if cid and name:
        parts.append(f"**{name}** (Customer ID **#{cid}**)")
    elif name:
        parts.append(f"**{name}**")
    if inv and inv != "N/A":
        parts.append(f"invoice `{inv}`")
    if total:
        parts.append(f"total **{total}**")
    if paid:
        parts.append(f"paid **{paid}**")
    if status:
        parts.append(f"status **{status}**")
    if mode and mode != "N/A":
        parts.append(f"payment mode **{mode}**")
    if pay_date and pay_date != "N/A":
        parts.append(f"paid on **{pay_date}**")
    if due and due != "N/A":
        parts.append(f"due date **{due}**")
    if email:
        parts.append(f"email `{email}`")
    if phone:
        parts.append(f"phone `{phone}`")
    return ", ".join(parts)


def _answer_from_previous_turn(user_text: str, messages: list, customer_id: int) -> str | None:
    """Answer follow-up questions using the previous AI response just like a human / ChatGPT."""
    prev_ais = _extract_previous_ai_turns(messages)
    if not prev_ais:
        return None
    last_ai = prev_ais[-1]
    text = re.sub(r"\s+", " ", (user_text or "").strip().lower())
    clean_text = re.sub(r"[^\w\s]", "", text).strip()

    # Follow-up pagination ("next", "more", "next page", "continue", "show more")
    if clean_text in {"next", "more", "next page", "continue", "show more", "yes", "ok", "yes please"}:
        offset_m = re.search(r"offset\s*=\s*(\d+)", last_ai, re.IGNORECASE)
        if offset_m:
            next_offset = int(offset_m.group(1))
            if "total customers" in last_ai.lower():
                return get_all_customers_list.invoke({"offset": next_offset})
            for st in ("Unpaid", "Overdue", "Paid", "Partially Paid", "All"):
                if f" {st.lower()} invoices" in last_ai.lower():
                    return get_invoice_report.invoke({"status": st, "offset": next_offset})
            return get_invoice_report.invoke({"status": "All", "offset": next_offset})

    # Action follow-ups on previous customer (e.g. "send email alert to them", "send sms")
    rows = _parse_markdown_rows(last_ai)
    has_ref = any(
        w in text
        for w in (
            "previous", "last answer", "above", "that", "them", "they", "their",
            "his", "her", "he", "she", "it", "same customer", "summarize",
            "summary", "explain", "more details", "what did you", "who was",
        )
    )

    if rows and any(k in text for k in ("send email", "email alert")) and has_ref:
        row = rows[0]
        if row.get("email"):
            from app.tools.customer_tools import send_email_alert
            return send_email_alert.invoke(
                {"customer_name": row.get("customer_name") or row.get("name") or "Customer", "email": row["email"]}
            )

    if rows and any(k in text for k in ("send sms", "sms alert")) and has_ref:
        row = rows[0]
        phone_val = row.get("contact_details") or row.get("phone")
        if phone_val:
            from app.tools.customer_tools import send_sms_alert
            return send_sms_alert.invoke(
                {"customer_name": row.get("customer_name") or row.get("name") or "Customer", "phone": phone_val}
            )

    # Check if user asks about a specific field/meaning from the previous answer
    asks_field = any(
        k in text
        for k in (
            "email", "phone", "mobile", "contact", "status", "paid", "unpaid",
            "overdue", "amount", "total", "due", "date", "mode", "method",
            "invoice", "name", "id", "summarize", "summary", "explain",
            "details", "how many", "why", "mean", "tell me more",
        )
    )
    if not (has_ref or (rows and asks_field and len(text.split()) <= 10)):
        return None

    if rows:
        # Check if user mentioned a row number or customer name from previous table
        selected_rows = rows
        for r in rows:
            r_name = (r.get("customer_name") or r.get("name") or "").lower()
            r_cid = r.get("customer_id") or ""
            if (r_name and r_name in text) or (r_cid and re.search(rf"\b{re.escape(r_cid)}\b", text)):
                selected_rows = [r]
                break

        first = selected_rows[0]
        if any(k in text for k in ("summarize", "summary", "explain", "what did you", "tell me more", "details", "previous")):
            if len(selected_rows) == 1:
                return f"Based on my previous response, here is the breakdown:\n\n- {_format_row_summary(first)}."
            preview = "\n".join(f"- {_format_row_summary(r)}" for r in selected_rows[:5])
            extra = f"\n\n*(Plus {len(selected_rows) - 5} more rows shown above — ask about any Customer ID or name to inspect it.)*" if len(selected_rows) > 5 else ""
            return f"Based on my previous response ({len(selected_rows)} records shown), here are the key details:\n\n{preview}{extra}"

        if len(selected_rows) == 1:
            name_label = first.get("customer_name") or first.get("name") or f"Customer #{first.get('customer_id', customer_id)}"
            if "email" in text and first.get("email"):
                return f"From the previous details, **{name_label}**'s email address is `{first['email']}`."
            if any(k in text for k in ("phone", "mobile", "contact")) and (first.get("contact_details") or first.get("phone")):
                ph = first.get("contact_details") or first.get("phone")
                return f"From the previous details, **{name_label}**'s contact number is `{ph}`."
            if "due" in text and first.get("due_date"):
                return f"Invoice `{first.get('invoice_no', 'N/A')}` for **{name_label}** has due date **{first['due_date']}** (Status: **{first.get('status', 'N/A')}**)."
            if any(k in text for k in ("mode", "method")) and (first.get("payment_method") or first.get("payment_mode")):
                pm = first.get("payment_method") or first.get("payment_mode")
                return f"The payment method recorded for **{name_label}** (`{first.get('invoice_no', 'N/A')}`) is **{pm}**."
            if any(k in text for k in ("amount", "total", "paid", "pending", "balance")):
                return (
                    f"For **{name_label}** (`{first.get('invoice_no', 'N/A')}`), the total amount is "
                    f"**{first.get('total_amount', first.get('total', '$0.00'))}**, paid amount is "
                    f"**{first.get('paid_amount', first.get('paid', '$0.00'))}**, and current status is "
                    f"**{first.get('status', first.get('payment_status', 'N/A'))}**."
                )
            if "status" in text:
                return f"**{name_label}**'s current status from my previous answer is **{first.get('status', first.get('payment_status', 'N/A'))}**."
            return f"From my previous answer: {_format_row_summary(first)}."

        # Multiple rows shown earlier
        matching = "\n".join(f"- {_format_row_summary(r)}" for r in selected_rows[:5])
        return f"From the {len(selected_rows)} records in my previous answer, here are the first few:\n\n{matching}\n\nLet me know which Customer ID or name you'd like to focus on!"

    # Fallback when previous AI message wasn't a table (free text)
    summary_snippet = last_ai if len(last_ai) <= 450 else last_ai[:450].rstrip() + "..."
    return f"Referring back to what I just shared:\n\n> {summary_snippet}\n\nWould you like me to clarify a specific Customer ID, invoice, or detail from this?"


def _looks_like_customer_name(text: str) -> bool:
    """Return True only if text looks like a person's name rather than a question or sentence."""
    words = [w for w in text.split() if w]
    if not (1 <= len(words) <= 3):
        return False
    if any(len(w) < 2 for w in words):
        return False
    if any(w in _NON_NAME_WORDS for w in words):
        return False
    return bool(re.fullmatch(r"[a-z]{2,20}(?:\s+[a-z]{2,20}){0,2}", text))


def _local_fallback_reply(user_text: str, customer_id: int, messages: list | None = None) -> str | None:
    """Provide a conversational, context-aware human response if external LLMs are unavailable."""
    raw = (user_text or "").strip()
    text = re.sub(r"\s+", " ", raw.lower())
    clean = re.sub(r"[^\w\s]", "", text).strip()
    if not text:
        return None

    # 1. Contextual follow-ups based on previous AI answer ("like ChatGPT / human")
    if messages:
        followup = _answer_from_previous_turn(raw, messages, customer_id)
        if followup is not None:
            return followup

    # 2. Identity / job / role questions (handles typos like "wt is your job")
    if (
        re.search(r"\b(?:what|wt|wht|tell me|explain)\b.*\b(?:your job|your role|you do|is your purpose|your work)\b", clean)
        or re.search(r"\b(?:who are you|what are you|introduce yourself|what can you do|how can you help)\b", clean)
        or clean in {"your job", "wt is your job", "what is your job", "who are you"}
    ):
        return (
            "I'm **Customer Support Assist**, your AI support assistant! Think of me as your billing and customer-desk teammate. My job is to help you right away with:\n\n"
            "1. **Customer & ID Lookups** — ask for any Customer ID (like `1003 customer details`) or customer name.\n"
            "2. **Invoice & Payment Tracking** — check latest invoices, paid vs. unpaid/overdue lists, total balances, `Online` (`UPI` / `Net Banking`) or `Cash` modes, and payment dates.\n"
            "3. **Follow-up Questions** — ask anything about a previous answer I gave (e.g., *\"what is their email?\"*, *\"is it paid?\"*, or *\"summarize that\"*).\n"
            "4. **Account & Ticket Help** — guide you through creating customer accounts with permanent IDs or escalating to a human agent via **Talk to Human**.\n\n"
            "What would you like to check next?"
        )

    # 3. Natural human greetings & conversational responses
    if clean in {"hi", "hello", "hey", "hii", "hlo", "good morning", "good afternoon", "good evening", "yo"}:
        return "Hello! Good to see you here. How can I help you today — would you like to check a Customer ID, review invoices, or ask a question?"

    if re.search(r"\bhow are you\b", clean):
        return "I'm doing great and ready to help! What can I look up or answer for you right now?"

    if clean in {"thanks", "thank you", "thank u", "thx", "ty", "great", "awesome", "nice", "cool", "ok", "okay", "got it"}:
        return "You're welcome! Let me know anytime if you need another customer lookup, invoice check, or follow-up question."

    if clean in {"bye", "goodbye", "see you", "exit"}:
        return "Take care! Feel free to start a new conversation whenever you need help again."

    # 4. Platform / workflow Q&A (Create Account, Customer Page, Payments, Human Handoff)
    if any(k in clean for k in ("create account", "new account", "permanent id", "register")):
        return (
            "To create a new customer account and get a permanent Customer ID:\n"
            "1. Click **Create Account** in the left sidebar.\n"
            "2. Enter the **Customer Name**, **Email Address**, **Mobile Number**, and a **Unique Password** (at least 6 characters).\n"
            "3. Click **Create Account** — the system generates their permanent numeric **Customer ID** right away, which can then be used on the **Customer Page**."
        )

    if any(k in clean for k in ("how to pay", "upi", "qr", "net banking", "payment option", "how can i pay")):
        return (
            "Payments can be recorded via **Online** (`UPI Payment` / `Net Banking`) or **Cash** with the payment date. "
            "If you want to record one right here in chat, just tell me the invoice number, mode (`Online` or `Cash`), and date (e.g., `pay invoice INV-2024-1016 online on 2026-12-16`)."
        )

    if any(k in clean for k in ("talk to human", "human agent", "ticket", "support agent")):
        return "If you'd like a human teammate to step in, click the **Talk to Human** button at the top right and I'll open a High-priority support ticket right away."

    # 5. Customer / invoice DB queries
    if any(w in text for w in ("invoice", "bill", "payment", "due", "paid", "unpaid")):
        return get_customer_invoices.invoke({"customer_id": customer_id})

    if any(w in text for w in ("detail", "profile", "account", "status", "email", "phone", "mobile")):
        return lookup_customer_by_id_markdown(customer_id, customer_id)

    # 6. Only look up by customer name if it genuinely looks like a person's name
    if _looks_like_customer_name(clean):
        res = get_customer_details_by_name.invoke({"customer_name": clean})
        if not res.startswith("No customer found"):
            return res

    # 7. Thoughtful human fallback for open-ended questions when external LLMs are offline
    return (
        f"I see your question: **\"{raw}\"**.\n\n"
        "Right now my live external AI model key isn't connected on the server, so I'm answering using my built-in support brain. "
        "I can still immediately answer questions about your **Customer IDs** (e.g., `1003 customer details`), **invoices & payments**, "
        "**follow-ups on my previous answer**, or **Support / Ticket steps** — just ask!"
    )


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
    if time.monotonic() < _GEMINI_AUTH_COOLDOWN.get(settings.GEMINI_API_KEY, 0.0):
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
                err_str = str(model_exc)
                logger.warning(f"Gemini fallback model {gemini_model} failed: {err_str}")
                if "401" in err_str or "UNAUTHENTICATED" in err_str or "API key not valid" in err_str:
                    _GEMINI_AUTH_COOLDOWN[settings.GEMINI_API_KEY] = time.monotonic() + 300.0
                    return None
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
        answer = _local_fallback_reply(latest_user_text, customer_id, messages)

    if not answer:
        answer = "Sorry, my AI brain is having trouble right now. Please try again later."

    return {"messages": [AIMessage(content=answer)], "next": "END"}