# AI Customer Support and Autonomous Ticket Resolution Agent

An enterprise-ready, full-stack Agentic AI system that transforms customer support queries into structured tickets, retrieves policy context using Retrieval-Augmented Generation (RAG), autonomously resolves routine inquiries with source citations, performs read-only business lookups, and escalates complex or sensitive requests to human support staff with complete execution traces.

Built according to the **AI Customer Support and Ticket Resolution Agent Technical Blueprint**.

---

## 1. System Architecture & Workflow

The backend coordinates a 5-node **LangGraph** state graph governed by a Supervisor with strict transition limits and confidence thresholds:

```
                      +-----------------------+
                      | Customer Input Query  |
                      +-----------+-----------+
                                  |
                                  v
                    +---------------------------+
                    | Interaction Agent (Node)  |
                    | Intent, Sentiment, Entity |
                    +-------------+-------------+
                                  |
                                  v
                   +-----------------------------+
                   | Classification Agent (Node) |
                   |  Category, Priority, Ticket |
                   +--------------+--------------+
                                  |
                                  v
                       /--------------------\
                      <   Supervisor Route   >
                       \--------------------/
                         /        |         \
         Needs Clarification      |      Urgent/Angry or Prompt Injection
                /                 |                   \
               v                  v                    v
      [Ask Clarification]  +---------------+   +------------------------+
              |            | Knowledge RAG |   | Escalation Agent (Node)|
             END           |  (ChromaDB)   |   | Human Assignment & Logs|
                           +-------+-------+   +-----------+------------+
                                   |                       |
                                   v                       v
                         +-------------------+            END
                         | Resolution Agent  |
                         | Grounded Answer,  |
                         |  Permitted Tools  |
                         +---------+---------+
                                   |
                                   v
                        /---------------------\
                       < Supervisor Evaluation >
                        \---------------------/
                          /                 \
            Confidence >= 0.70         Confidence < 0.70
         & Grounded & Safe Action      or Sensitive Action (Refund/Cancel)
                      /                         \
                     v                           v
         +-----------------------+    +----------------------+
         | Awaiting Customer     |    | Queue for Approval   |
         | Confirmation (Answer) |    | & Route to Human     |
         +-----------------------+    +----------------------+
```

### Autonomy Boundaries
- **Autonomous (Safe)**: Understanding queries, classifying intent and priority, retrieving knowledge base policies, read-only business lookups (e.g. `get_order_status`), answering with source citations, and routing to human queues by workload.
- **Human Approval Required (Sensitive)**: Refunds, order cancellations, account modifications, data deletion, low-confidence answers (< 0.70), off-topic queries, and disputed resolutions.

---

## 2. Technology Stack

| Layer | Technology | Details |
|---|---|---|
| **Frontend** | Next.js 14 (App Router) + React 18 + Tailwind CSS | Responsive SaaS UI with Lucide React icons, multi-turn chat, ticket tracking, agent timeline trace, analytics, KB manager, and approval queue. |
| **Backend** | FastAPI (Python 3.11+) | Async REST API, Pydantic v2 validation, CORS configuration, and OpenAPI docs at `/docs`. |
| **Agent Framework** | LangGraph + LangChain Core | Explicit typed state graph (`SupportAgentState`) with conditional edges, versioned prompt templates (`agents/prompts/`), and safety caps. |
| **Vector DB (RAG)** | ChromaDB | Persistent local vector store with deterministic offline embeddings (`LocalHashEmbeddingFunction`) and category metadata filtering. |
| **Relational Database** | SQLAlchemy 2 + SQLite / PostgreSQL | Tables: `users`, `tickets`, `conversations`, `ticket_assignments`, `knowledge_documents`, `agent_logs`, `approvals`, `mock_orders`. |
| **LLM Integration** | Google Gemini (via AI Studio) | Structured JSON outputs with retry, Pydantic validation, untrusted-input delimiters, and deterministic heuristic fallback. |
| **Authentication** | JWT (python-jose) + Bcrypt | Role-Based Access Control (`customer`, `agent`, `admin`), forced `customer` role on public registration, and row-level ticket/order isolation. |

---

## 3. Directory Structure

```
├── PROJECT_SPEC.md                      # Blueprint specification
├── backend/
│   ├── app/
│   │   ├── main.py                      # FastAPI entry point, CORS, lifespan, health checks
│   │   ├── core/                        # config.py, security.py, logging.py (PII masking)
│   │   ├── db/                          # models.py, session.py (schema init & seed data)
│   │   ├── api/                         # Routers: auth, chat, tickets, kb, approvals, metrics, agent
│   │   ├── schemas/                     # Pydantic v2 request/response models
│   │   ├── services/                    # llm_service, rag_service, order_service, ticket_service
│   │   └── agents/                      # graph.py, state.py, prompts/, tools/, nodes/
│   ├── tests/                           # Pytest suite (20 test cases)
│   ├── scripts/
│   │   └── evaluate_scenarios.py        # Benchmark evaluation script (8 scenarios)
│   ├── requirements.txt                 # Backend Python dependencies
│   └── .env.example                     # Environment configuration template
├── frontend/
│   ├── src/
│   │   ├── app/                         # Next.js App Router pages (/, /login, /chat, /tickets, /admin/*)
│   │   ├── components/                  # Navbar, AgentTraceTimeline
│   │   └── lib/                         # api.ts (typed client), auth.ts (session manager)
│   ├── next.config.mjs                  # Next.js configuration
│   ├── package.json                     # Frontend npm dependencies
│   ├── tailwind.config.ts               # Tailwind CSS theme configuration
│   └── tsconfig.json                    # TypeScript compiler configuration
├── data/
│   └── kb_docs/                         # 10 verified knowledge base policy documents
└── README.md
```

---

## 4. Getting Started

### Prerequisites
- Python 3.10+ (tested on Python 3.11.5)
- Node.js 18+ (tested on Node v24.22.3) and npm

### Backend Setup
1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. *(Optional)* Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Configure environment variables (optional; sensible defaults are built in):
   ```powershell
   Copy-Item .env.example .env
   ```
   To enable live Google Gemini API calls, set `GEMINI_API_KEY` in `backend/.env`:
   ```ini
   GEMINI_API_KEY="your-gemini-api-key-here"
   ```
   *If left blank, the application automatically runs with its built-in deterministic grounded fallback engine.*

5. Start the backend server:
   ```bash
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
   FastAPI interactive documentation will be available at: **http://127.0.0.1:8000/docs**

---

### Frontend Setup
1. Open a new terminal and navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install npm dependencies:
   ```bash
   npm install
   ```
3. Start the Next.js development server (or production server after `npm run build`):
   ```bash
   npm run dev
   ```
4. Open your browser and navigate to: **http://localhost:3000**

---

## 5. Seeded Accounts & Mock Orders

The database initializes automatically on first run with demo accounts and syncs the 10 baseline policy files from `data/kb_docs/`:

| Role | Name | Email | Password |
|---|---|---|---|
| **Customer** | John Customer | `customer@example.com` | `customer123` |
| **Agent** | Alex Support | `agent@support.com` | `agent123` |
| **Admin** | Sarah Admin | `admin@support.com` | `admin123` |

### Pre-loaded Mock Orders
- **Order #4821**: Status: `payment_pending`, Amount: `$149.99` (Wireless Noise-Canceling Headphones, owned by `customer@example.com`).
- **Order #7742**: Status: `shipped`, Tracking: `FEDEX-9284710293` (Ergonomic Bluetooth Keyboard, owned by `customer@example.com`).
- **Order #9103**: Status: `confirmed`, Amount: `$299.00` (Smart Home Security Hub Kit, owned by `alice@example.com`).

---

## 6. Testing & Production Build

### Backend Pytest Suite
Run all 20 automated tests:
```bash
cd backend
python -m pytest tests -v
```

### Scenario Evaluation Benchmark
Run the 8-scenario evaluation benchmark:
```bash
cd backend
python scripts/evaluate_scenarios.py
```

### Frontend Type-Check & Production Build
```bash
cd frontend
npx tsc --noEmit
npm run build
```

---

## 7. Key Features

1. **Customer Support Chat (`/chat` & `/chat?ticket_id=...`)**:
   - Multi-turn conversation with clarification loop persistence.
   - Grounded knowledge base citations with similarity match percentages.
   - Ticket category, priority, confidence, and status badges.
   - "Talk to Human" escalation and "Confirm Resolution" actions.

2. **Customer Ticket Tracking (`/tickets`)**:
   - Filter and search tickets by ID, status, and category.
   - Resume any existing ticket conversation directly in `/chat?ticket_id=...`.

3. **Admin Operations Hub (`/admin` & `/admin/tickets/[id]`)**:
   - KPI cards and Category/Priority distribution charts.
   - Multi-attribute filtering (Status, Priority, Category, Resolved By, Search).
   - Detailed ticket view with **Agent Activity Timeline**, staff assignment dropdown, inline sensitive approval buttons, manual escalation, agent re-run, and human reply box.

4. **Sensitive Actions Approval Queue (`/admin/approvals`)**:
   - Human-in-the-loop review for AI-proposed refunds and order cancellations with supervisor audit notes and mock-order state updates.

5. **Knowledge Base Manager (`/admin/kb`)**:
   - Upload Markdown/text policy documents (or paste text), delete documents & vectors, and test semantic retrieval with category filtering in the Vector Search Inspector.
