import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.nodes import _invoke_tool, agent_node
from app.database.connection import Base, get_db
from app.database.models import Billing, Customer, Invoice, Payment, SupportTicket
from app.main import app
from app.services.authentication import create_access_token
from app.services.rag_service import RAGService
from app.tools import customer_tools


class BackendTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=cls.engine
        )
        Base.metadata.create_all(bind=cls.engine)

        def override_get_db():
            db = cls.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        # Clear in-process caches and clean all tables between tests
        customer_tools._TOOL_CACHE.clear()
        db = self.TestingSessionLocal()
        try:
            for model in (Payment, Billing, Invoice, SupportTicket, Customer):
                db.query(model).delete()
            from app.database.models import Conversation, ConversationMessage
            db.query(ConversationMessage).delete()
            db.query(Conversation).delete()
            db.commit()
        finally:
            db.close()

    def _register_and_login(
        self,
        name="Test User",
        email="test@example.com",
        phone="+911234567890",
        password="Password@123",
    ):
        reg = self.client.post(
            "/api/auth/register",
            json={
                "full_name": name,
                "email": email,
                "phone": phone,
                "password": password,
            },
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        login = self.client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )
        self.assertEqual(login.status_code, 200, login.text)
        token = login.json()["access_token"]
        return reg.json(), {"Authorization": f"Bearer {token}"}

    def test_auth_register_login_and_validation(self):
        user, headers = self._register_and_login()
        self.assertEqual(user["email"], "test@example.com")

        # Duplicate email rejected
        dup_email = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Other",
                "email": "test@example.com",
                "phone": "+919999999999",
                "password": "Password@123",
            },
        )
        self.assertEqual(dup_email.status_code, 400)

        # Duplicate phone rejected
        dup_phone = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Other",
                "email": "other@example.com",
                "phone": "+911234567890",
                "password": "Password@123",
            },
        )
        self.assertEqual(dup_phone.status_code, 400)

        # >72 byte password rejected cleanly with 422 (not 500)
        long_pw = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Long PW",
                "email": "longpw@example.com",
                "phone": "+918888888888",
                "password": "a" * 80,
            },
        )
        self.assertEqual(long_pw.status_code, 422)

        # Wrong password rejected with 401 (including >72 byte password)
        bad_login = self.client.post(
            "/api/auth/login",
            json={"email": "test@example.com", "password": "a" * 80},
        )
        self.assertEqual(bad_login.status_code, 401)

        # Profile endpoint works
        me = self.client.get("/api/customers/me", headers=headers)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["full_name"], "Test User")

        # Customer ID + password login works and returns customer details
        portal_ok = self.client.post(
            "/api/auth/customer-login",
            json={"customer_id": user["customer_id"], "password": "Password@123"},
        )
        self.assertEqual(portal_ok.status_code, 200)
        portal_body = portal_ok.json()
        self.assertEqual(portal_body["customer"]["customer_id"], user["customer_id"])
        self.assertEqual(portal_body["customer"]["email"], "test@example.com")
        self.assertEqual(portal_body["summary"]["total_invoices"], 0)

        # Wrong customer_id or password rejected with 401
        portal_bad = self.client.post(
            "/api/auth/customer-login",
            json={"customer_id": user["customer_id"], "password": "WrongPassword"},
        )
        self.assertEqual(portal_bad.status_code, 401)

        # Mismatched customer_id claim in token is rejected
        forged_token = create_access_token(
            {"sub": "test@example.com", "customer_id": user["customer_id"] + 999}
        )
        bad_me = self.client.get(
            "/api/customers/me", headers={"Authorization": f"Bearer {forged_token}"}
        )
        self.assertEqual(bad_me.status_code, 401)

    def test_invoices_billing_payments_tickets_and_dashboard(self):
        user1, headers1 = self._register_and_login(
            name="Alice", email="alice@example.com", phone="+911111111111"
        )
        user2, headers2 = self._register_and_login(
            name="Bob", email="bob@example.com", phone="+912222222222"
        )

        db = self.TestingSessionLocal()
        try:
            inv1 = Invoice(
                customer_id=user1["customer_id"],
                invoice_number="INV-101",
                invoice_date=datetime.now(timezone.utc).date(),
                due_date=datetime.now(timezone.utc).date() + timedelta(days=10),
                subtotal=100.0,
                tax_amount=18.0,
                total_amount=118.0,
                paid_amount=0.0,
                invoice_status="Unpaid",
            )
            inv2 = Invoice(
                customer_id=user1["customer_id"],
                invoice_number="INV-102",
                invoice_date=datetime.now(timezone.utc).date(),
                due_date=datetime.now(timezone.utc).date() + timedelta(days=10),
                subtotal=200.0,
                tax_amount=36.0,
                total_amount=236.0,
                paid_amount=236.0,
                payment_mode="UPI",
                invoice_status="Paid",
            )
            db.add_all([inv1, inv2])
            db.commit()
            db.refresh(inv2)

            db.add(
                Payment(
                    customer_id=user1["customer_id"],
                    invoice_id=inv2.invoice_id,
                    payment_amount=236.0,
                    payment_method="UPI",
                    payment_status="Success",
                    transaction_reference="TXN-102",
                )
            )
            db.add(
                Billing(
                    customer_id=user1["customer_id"],
                    billing_period="2026-12",
                    billing_amount=354.0,
                    paid_amount=236.0,
                    outstanding_amount=118.0,
                    due_date=date(2026, 12, 31),
                    billing_status="Pending",
                )
            )
            db.commit()
        finally:
            db.close()

        invs = self.client.get("/api/invoices", headers=headers1)
        self.assertEqual(invs.status_code, 200)
        self.assertEqual(len(invs.json()), 2)

        latest = self.client.get("/api/invoices/latest", headers=headers1)
        self.assertEqual(latest.status_code, 200)
        self.assertEqual(latest.json()["invoice_number"], "INV-102")

        # User 2 has no invoices
        self.assertEqual(
            self.client.get("/api/invoices/latest", headers=headers2).status_code, 404
        )

        # Billing and payments
        self.assertEqual(
            len(self.client.get("/api/billing", headers=headers1).json()), 1
        )
        self.assertEqual(
            len(self.client.get("/api/payments", headers=headers1).json()), 1
        )

        # Tickets CRUD + isolation
        t_res = self.client.post(
            "/api/tickets",
            headers=headers1,
            json={
                "issue_category": "Billing",
                "description": "Need invoice copy",
                "priority": "high",
            },
        )
        self.assertEqual(t_res.status_code, 201)
        ticket = t_res.json()
        self.assertEqual(ticket["priority"], "High")

        # Invalid priority rejected
        bad_t = self.client.post(
            "/api/tickets",
            headers=headers1,
            json={
                "issue_category": "Billing",
                "description": "Test",
                "priority": "InvalidPrio",
            },
        )
        self.assertEqual(bad_t.status_code, 422)

        # User 2 cannot read User 1's ticket
        self.assertEqual(
            self.client.get(
                f"/api/tickets/{ticket['ticket_id']}", headers=headers2
            ).status_code,
            404,
        )

        # Dashboard summary returns real DB counts
        dash = self.client.get("/api/customers/dashboard", headers=headers1)
        self.assertEqual(dash.status_code, 200)
        d = dash.json()
        self.assertEqual(d["total_tickets"], 1)
        self.assertEqual(d["total_invoices"], 2)
        self.assertEqual(d["paid_invoices"], 1)
        self.assertEqual(d["unpaid_invoices"], 1)
        self.assertEqual(d["total_customers"], 2)
        self.assertEqual(d["active_customers"], 2)
        self.assertEqual(d["paid_customers"], 0)
        self.assertEqual(d["unpaid_customers"], 1)
        self.assertEqual(d["overdue_customers"], 0)
        self.assertEqual(d["online_payments"], 1)
        self.assertEqual(d["my_invoices"], 2)
        self.assertEqual(len(d["weekly_activity"]), 7)
        self.assertEqual(len(d["weekly_storage_trend"]), 8)

        # Non-agent user is forbidden from admin invoices report
        self.assertEqual(
            self.client.get("/api/customers/invoices-report", headers=headers1).status_code,
            403,
        )

        # Agent account can browse/search/filter all customer invoices
        _, agent_headers = self._register_and_login(
            name="Agent", email="agent@example.com", phone="+910000000000"
        )
        all_rep = self.client.get(
            "/api/customers/invoices-report?status=all&page=1&page_size=1",
            headers=agent_headers,
        )
        self.assertEqual(all_rep.status_code, 200)
        self.assertEqual(all_rep.json()["total"], 2)
        self.assertEqual(len(all_rep.json()["items"]), 1)

        search_rep = self.client.get(
            "/api/customers/invoices-report?search=INV-101",
            headers=agent_headers,
        )
        self.assertEqual(search_rep.status_code, 200)
        self.assertEqual(search_rep.json()["total"], 1)
        self.assertEqual(search_rep.json()["items"][0]["invoice_number"], "INV-101")

        # Pay invoice with Cash / Online and payment date
        pay_res = self.client.post(
            "/api/invoices/pay",
            headers=agent_headers,
            json={
                "invoice_number": "INV-101",
                "payment_mode": "Cash",
                "payment_date": "2026-12-14",
            },
        )
        self.assertEqual(pay_res.status_code, 200)
        self.assertEqual(pay_res.json()["invoice_status"], "Paid")
        self.assertEqual(pay_res.json()["payment_mode"], "Cash")
        self.assertTrue(pay_res.json()["payment_date"].startswith("2026-12-14"))

        bad_mode = self.client.post(
            "/api/invoices/pay",
            headers=agent_headers,
            json={"invoice_number": "INV-101", "payment_mode": "Crypto"},
        )
        self.assertEqual(bad_mode.status_code, 422)

    def test_customer_tools_with_null_safety_and_joins(self):
        user, _ = self._register_and_login(
            name="Null Check", email="null@example.com", phone="+913333333333"
        )
        cid = user["customer_id"]
        db = self.TestingSessionLocal()
        try:
            db.add(
                Invoice(
                    customer_id=cid,
                    invoice_number="INV-NULL-1",
                    invoice_date=date(2026, 12, 1),
                    due_date=date(2026, 12, 15),
                    subtotal=100.0,
                    tax_amount=18.0,
                    total_amount=118.0,
                    paid_amount=None,
                    invoice_status="Unpaid",
                )
            )
            db.add(
                Invoice(
                    customer_id=cid,
                    invoice_number="INV-PART-1",
                    invoice_date=date(2026, 12, 2),
                    due_date=date(2026, 12, 16),
                    subtotal=200.0,
                    tax_amount=36.0,
                    total_amount=236.0,
                    paid_amount=100.0,
                    invoice_status="Partially Paid",
                )
            )
            db.commit()
        finally:
            db.close()

        with patch.object(customer_tools, "SessionLocal", self.TestingSessionLocal):
            all_invs_out = customer_tools.get_customer_invoices.invoke({"customer_id": cid})
            self.assertIn("INV-NULL-1", all_invs_out)
            self.assertIn("INV-PART-1", all_invs_out)

            latest_out = customer_tools.get_latest_invoice.invoke({"customer_id": cid})
            self.assertIn("INV-PART-1", latest_out)
            self.assertIn("Customer ID", latest_out)
            self.assertIn("Null Check", latest_out)

            all_cust_out = customer_tools.get_all_customers_list.invoke({})
            for col in (
                "Customer ID",
                "Customer Name",
                "Contact Details",
                "Email",
                "Invoice No",
                "Date",
                "Due Date",
                "Total Amount",
                "Paid Amount",
                "Payment Method",
                "Paid Amount Date",
            ):
                self.assertIn(col, all_cust_out)

            unpaid_cnt = customer_tools.get_unpaid_invoices_count.invoke({})
            self.assertIn("| Unpaid / Overdue Invoices | 1 |", unpaid_cnt)
            self.assertIn("$118.00", unpaid_cnt)

            pay_tool_out = customer_tools.record_invoice_payment.invoke(
                {
                    "customer_id": cid,
                    "invoice_number": "INV-NULL-1",
                    "payment_mode": "Online",
                    "payment_date": "2026-12-14",
                }
            )
            self.assertIn("Online", pay_tool_out)
            self.assertIn("2026-12-14", pay_tool_out)

            by_name_out = customer_tools.get_customer_details_by_name.invoke(
                {"customer_name": "Null"}
            )
            self.assertIn("Null Check", by_name_out)

            unpaid_after_pay = customer_tools.get_unpaid_invoices_count.invoke({})
            self.assertIn("| Unpaid / Overdue Invoices | 0 |", unpaid_after_pay)

            report_partial = customer_tools.get_invoice_report.invoke(
                {"status": "Partially Paid"}
            )
            self.assertIn("INV-PART-1", report_partial)

            report_paged = customer_tools.get_invoice_report.invoke(
                {"status": "All", "limit": 1, "offset": 1}
            )
            self.assertIn("Showing 2-2 of 2 total All invoices", report_paged)

            report_bad = customer_tools.get_invoice_report.invoke({"status": "Bogus"})
            self.assertIn("Unsupported invoice status", report_bad)

            email_res = customer_tools.send_email_alert.invoke(
                {"customer_name": "Null Check", "email": "null@example.com"}
            )
            self.assertIn("successfully sent", email_res)

            blank_email = customer_tools.send_email_alert.invoke(
                {"customer_name": "Null Check", "email": "  "}
            )
            self.assertIn("missing", blank_email)

            ticket_res = customer_tools.create_support_ticket.invoke(
                {
                    "customer_id": cid,
                    "issue_category": "Billing",
                    "description": "Wrong tax",
                    "priority": "High",
                }
            )
            self.assertIn("created successfully", ticket_res)

    def test_agent_node_tool_dispatch_and_tool_message_protocol(self):
        with patch.object(customer_tools, "SessionLocal", self.TestingSessionLocal):
            # Test _invoke_tool directly for multi-arg and zero-arg tools
            email_out = _invoke_tool(
                customer_tools.send_email_alert,
                {"customer_name": "Agent", "email": "agent@example.com"},
                customer_id=1,
            )
            self.assertIn("agent@example.com", email_out)

            sms_out = _invoke_tool(
                customer_tools.send_sms_alert,
                {"customer_name": "Agent", "phone": "+919876543210"},
                customer_id=1,
            )
            self.assertIn("+919876543210", sms_out)

            # Extra hallucinated customer_id is stripped for zero-arg tool
            count_out = _invoke_tool(
                customer_tools.get_unpaid_invoices_count,
                {"customer_id": 1},
                customer_id=1,
            )
            self.assertIn("Unpaid / Overdue Invoices", count_out)

            # Verify agent_node passes ToolMessage with matching tool_call_id
            tool_call_msg = AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "send_email_alert",
                        "args": {"customer_name": "Agent", "email": "agent@example.com"},
                        "id": "call_abc_123",
                        "type": "tool_call",
                    }
                ],
            )
            final_msg = AIMessage(content="Email sent to Agent.")

            mock_llm = MagicMock()
            mock_llm_tools = MagicMock()
            mock_llm_tools.invoke.side_effect = [tool_call_msg, final_msg]

            with patch("app.agent.nodes._get_cached_llms", return_value=(mock_llm, mock_llm_tools)):
                out = agent_node(
                    {
                        "messages": [HumanMessage(content="Send email to Agent")],
                        "customer_id": 1,
                        "intent": "",
                    }
                )
            self.assertEqual(out["messages"][-1].content, "Email sent to Agent.")
            passed_messages = mock_llm_tools.invoke.call_args[0][0]
            tool_msgs = [m for m in passed_messages if isinstance(m, ToolMessage)]
            self.assertEqual(len(tool_msgs), 1)
            self.assertEqual(tool_msgs[0].tool_call_id, "call_abc_123")
            self.assertIn("successfully sent", tool_msgs[0].content)

            # Verify fast-path resolves common DB query without any LLM call
            with patch("app.agent.nodes._get_cached_llms") as mock_cached:
                out_fast = agent_node(
                    {
                        "messages": [HumanMessage(content="non paid list")],
                        "customer_id": 1,
                        "intent": "",
                    }
                )
            mock_cached.assert_not_called()
            self.assertIn("invoices", out_fast["messages"][-1].content.lower())

            # Verify fast-path resolves explicit numeric Customer ID lookup without LLM call
            db_cid = self.TestingSessionLocal()
            try:
                cust_new = Customer(
                    full_name="Fast Lookup",
                    email="agent@example.com",
                    phone="+919900112233",
                    password_hash="x",
                )
                cust_target = Customer(
                    customer_id=1003,
                    full_name="New Customer 1003",
                    email="cust1003@example.com",
                    phone="+919900112244",
                    password_hash="x",
                )
                db_cid.add_all([cust_new, cust_target])
                db_cid.commit()
                db_cid.refresh(cust_new)
                agent_cid = cust_new.customer_id
            finally:
                db_cid.close()

            with patch("app.agent.nodes._get_cached_llms") as mock_cached_cid:
                out_cid = agent_node(
                    {
                        "messages": [HumanMessage(content="1003 customer details")],
                        "customer_id": agent_cid,
                        "intent": "",
                    }
                )
                out_denied = agent_node(
                    {
                        "messages": [HumanMessage(content="1 customer details")],
                        "customer_id": 1003,
                        "intent": "",
                    }
                )
            mock_cached_cid.assert_not_called()
            self.assertIn("New Customer 1003", out_cid["messages"][-1].content)
            self.assertIn("cust1003@example.com", out_cid["messages"][-1].content)
            self.assertIn("Access denied", out_denied["messages"][-1].content)

            # Verify direct-return table tools skip redundant second LLM call when LLM is used
            report_call = AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "get_invoice_report",
                        "args": {"status": "Unpaid", "offset": 0},
                        "id": "call_report_1",
                        "type": "tool_call",
                    }
                ],
            )
            mock_llm2 = MagicMock()
            mock_llm_tools2 = MagicMock()
            mock_llm_tools2.invoke.return_value = report_call

            with patch("app.agent.nodes._get_cached_llms", return_value=(mock_llm2, mock_llm_tools2)):
                out2 = agent_node(
                    {
                        "messages": [HumanMessage(content="show unpaid invoices with offset 0")],
                        "customer_id": 1,
                        "intent": "",
                    }
                )
            self.assertEqual(mock_llm_tools2.invoke.call_count, 1)
            self.assertIn("invoices", out2["messages"][-1].content.lower())

            # Verify conversational & memory-aware human fallback when LLMs are unavailable
            from app.agent.nodes import _local_fallback_reply

            job_reply = _local_fallback_reply("wt is your job", agent_cid, [])
            self.assertIn("Customer Support Assist", job_reply)
            self.assertNotIn("No customer found", job_reply)

            followup_email = _local_fallback_reply(
                "what is their email from previous answer?",
                agent_cid,
                [
                    HumanMessage(content="1003 customer details"),
                    AIMessage(content=out_cid["messages"][-1].content),
                ],
            )
            self.assertIn("cust1003@example.com", followup_email)

            followup_summary = _local_fallback_reply(
                "summarize your previous answer",
                agent_cid,
                [
                    HumanMessage(content="1003 customer details"),
                    AIMessage(content=out_cid["messages"][-1].content),
                ],
            )
            self.assertIn("New Customer 1003", followup_summary)

    def test_chat_endpoint_multi_turn_and_isolation(self):
        _, headers1 = self._register_and_login(
            name="Chat User 1", email="c1@example.com", phone="+914444444444"
        )
        _, headers2 = self._register_and_login(
            name="Chat User 2", email="c2@example.com", phone="+915555555555"
        )

        # Empty message rejected
        empty_res = self.client.post(
            "/api/chat", headers=headers1, json={"message": "   "}
        )
        self.assertEqual(empty_res.status_code, 422)

        with patch("app.api.chat.app_graph.invoke") as mock_invoke:
            mock_invoke.return_value = {"messages": [AIMessage(content="Hello back!")]}
            r1 = self.client.post(
                "/api/chat", headers=headers1, json={"message": "Hi there"}
            )
            self.assertEqual(r1.status_code, 200)
            thread_id = r1.json()["thread_id"]
            self.assertTrue(thread_id)

            mock_invoke.return_value = {
                "messages": [AIMessage(content="Remembered context!")]
            }
            r2 = self.client.post(
                "/api/chat",
                headers=headers1,
                json={"message": "What did I say?", "thread_id": thread_id},
            )
            self.assertEqual(r2.status_code, 200)
            # Second invocation received history (Human + AI + new Human = 3 messages)
            passed_msgs = mock_invoke.call_args[0][0]["messages"]
            self.assertEqual(len(passed_msgs), 3)

            # History endpoint works for owner, 404 for another user
            hist = self.client.get(
                f"/api/chat/history?thread_id={thread_id}", headers=headers1
            )
            self.assertEqual(hist.status_code, 200)
            self.assertEqual(len(hist.json()), 4)

            hist_other = self.client.get(
                f"/api/chat/history?thread_id={thread_id}", headers=headers2
            )
            self.assertEqual(hist_other.status_code, 404)

    def test_rag_service_load_and_search(self):
        rag = RAGService()
        count = rag.load_knowledge_base(
            [
                "Customers can request a refund within 30 days of purchase.",
                "To update billing address, open the Billing section in settings.",
            ]
        )
        self.assertEqual(count, 2)
        hits = rag.search("refund policy 30 days", k=1)
        self.assertEqual(len(hits), 1)
        self.assertIn("refund", hits[0].lower())


if __name__ == "__main__":
    unittest.main()
