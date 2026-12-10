# AI Customer Support and Ticket Resolution Agent: Project Specification

## 1. Project Overview
A full-stack, autonomous AI customer support and ticket resolution system. Customers describe issues in natural language, and an Agentic AI workflow classifies the query, searches a grounded knowledge base (RAG), resolves safe routine inquiries autonomously with source citations, executes permitted business actions (e.g. mock order status lookup), requests human approval for sensitive actions (e.g. refunds), and escalates complex, ambiguous, or urgent/distressed cases to human support staff with structured summaries.

## 2. Technology Stack
- **Frontend**: Next.js 14+ (App Router), React, TypeScript, Tailwind CSS, Lucide React icons.
- **Backend**: FastAPI (Python 3.10+), Pydantic v2, SQLAlchemy 2 (SQLite local default, PostgreSQL ready via `DATABASE_URL`), python-jose (JWT), passlib[bcrypt].
- **Agent Orchestrator**: LangGraph state graph with Supervisor routing 5 specialized agent nodes.
- **LLM & Embeddings**: Google Gemini API (with deterministic fallback/mock engine for offline/test environments).
- **Vector Database**: ChromaDB (persistent local vector storage with metadata filtering).
- **Database Schema**: 6 core relational tables (`users`, `tickets`, `conversations`, `ticket_assignments`, `knowledge_documents`, `agent_logs`) + `approvals` + `mock_orders`.

## 3. Database Schema
1. **users**: `id` (UUID/str), `name`, `email` (unique), `password_hash`, `role` (customer | agent | admin), `created_at`
2. **tickets**: `id` (e.g. T-1001), `customer_id` (FK users), `subject`, `category` (Payment | Order | Account | Technical | Other), `priority` (Low | Medium | High | Urgent), `status` (new | classified | in_progress_ai | awaiting_customer_confirmation | escalated | assigned | in_progress_human | resolved | closed), `intent`, `sentiment`, `ai_confidence`, `resolved_by` (ai | human | null), `created_at`, `updated_at`, `resolved_at`
3. **conversations / messages**: `id` (int/str), `ticket_id` (FK tickets), `sender_type` (customer | ai | human), `sender_id` (nullable FK), `content`, `sources` (JSON array of cited KB chunks), `created_at`
4. **ticket_assignments**: `id`, `ticket_id` (FK), `assigned_to` (FK users), `assigned_by` (ai | admin), `reason`, `status`, `assigned_at`
5. **knowledge_documents**: `id`, `title`, `source_file`, `category`, `chunk_count`, `uploaded_by` (FK), `created_at`
6. **agent_logs**: `id`, `ticket_id` (FK), `agent_name`, `input_summary`, `output_summary`, `tool_called`, `decision`, `confidence`, `latency_ms`, `tokens_used`, `error`, `created_at`
7. **approvals**: `id`, `ticket_id` (FK), `action` (refund | account_cancellation | data_deletion), `details` (JSON), `requested_by` (ai), `approved_by` (FK users / null), `status` (pending | approved | rejected), `created_at`, `resolved_at`
8. **mock_orders**: `order_id` (e.g. "4821"), `customer_email`, `status` (payment_pending | confirmed | processing | shipped | delivered | cancelled), `amount`, `items`, `tracking_number`, `created_at`

## 4. Agent Architecture (LangGraph State Graph)
### Shared State (`SupportAgentState`)
- `ticket_id`: str
- `messages`: list of dicts/BaseMessage
- `customer_id`: str
- `intent`: str
- `entities`: dict (e.g., `{"order_id": "4821", "amount": "$99"}`)
- `category`: str
- `priority`: str
- `sentiment`: str
- `needs_clarification`: bool
- `clarification_prompt`: str
- `retrieved_chunks`: list of dicts (title, snippet, score, category)
- `draft_reply`: str
- `confidence`: float (0.0 to 1.0)
- `grounded`: bool
- `proposed_actions`: list of dicts
- `needs_approval`: bool
- `needs_human`: bool
- `escalation_reason`: str
- `step_count`: int (guard limit: max 6)

### Nodes
1. **Customer Interaction Agent (`interaction`)**: Analyzes customer message, extracts intent, entities, sentiment, determines if crucial information is missing.
2. **Ticket Classification Agent (`classification`)**: Assigns Category, Priority (with sentiment boosting for distressed/angry), creates/updates ticket.
3. **Supervisor Agent (`supervisor`)**: Enforces safety thresholds:
   - If `needs_clarification`: ask customer, end turn.
   - If sensitive category/intent or urgent+angry: route to `escalation`.
   - Else: route to `retrieval`.
   - After retrieval: route to `resolution`.
   - After resolution: if `confidence >= 0.7` and `grounded` and no sensitive action needing approval: send reply (`awaiting_customer_confirmation`).
   - If sensitive action (e.g. refund): queue in `approvals` and route to `escalation`.
   - If `confidence < 0.7`: route to `escalation`.
4. **Knowledge Retrieval Agent (`retrieval`)**: Embeds query, performs vector search against ChromaDB, filters by category if appropriate, extracts top-k chunks.
5. **Resolution Agent (`resolution`)**: Grounds reply strictly on retrieved chunks and permitted tools (e.g. `get_order_status`), calculates groundedness and confidence.
6. **Escalation Agent (`escalation`)**: Generates structured escalation summary, assigns human agent by workload/category, updates status to `escalated` or `assigned`.

## 5. API Endpoints
- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET  /api/auth/me`
- `POST /api/chat/message` (sends message, auto-creates ticket, executes agent workflow, returns AI reply)
- `GET  /api/chat/{ticket_id}/messages`
- `POST /api/tickets`
- `GET  /api/tickets` (filtered by status, priority, category)
- `GET  /api/tickets/{id}`
- `PATCH /api/tickets/{id}`
- `POST /api/tickets/{id}/reply`
- `POST /api/tickets/{id}/escalate`
- `POST /api/tickets/{id}/assign`
- `GET  /api/tickets/{id}/agent-logs`
- `POST /api/kb/documents` (upload / ingest)
- `GET  /api/kb/documents`
- `DELETE /api/kb/documents/{id}`
- `POST /api/kb/search`
- `POST /api/agent/run/{ticket_id}` (re-run agent workflow)
- `GET  /api/approvals`
- `POST /api/approvals/{id}/decision` (approve / reject)
- `GET  /api/metrics/summary` (analytics KPIs)
