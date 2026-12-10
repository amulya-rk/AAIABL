# AI Customer Support and Autonomous Ticket Resolution Agent

An enterprise-ready, full-stack Agentic AI system that transforms customer support queries into structured tickets, retrieves policy context using Retrieval-Augmented Generation (RAG), autonomously resolves routine inquiries with source citations, performs read-only business lookups, and escalates complex or sensitive requests to human support staff with complete execution traces.

Built strictly according to the **AI Customer Support and Ticket Resolution Agent Technical Blueprint**.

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
         & Grounded & Safe Action      or Sensitive Action (Refund)
                      /                         \
                     v                           v
         +-----------------------+    +----------------------+
         | Awaiting Customer     |    | Queue for Approval   |
         | Confirmation (Answer) |    | & Route to Human     |
         +-----------------------+    +----------------------+
```

### Autonomy Boundaries
- **Autonomous (Safe)**: Understanding queries, classifying intent and priority, retrieving knowledge base policies, read-only business lookups (e.g. `get_order_status`), answering with source citations, and routing to human queues.
- **Human Approval Required (Sensitive)**: Refunds, order cancellations after fulfillment, account modifications, data deletion, low-confidence answers (< 0.70), and disputed resolutions.

---

## 2. Technology Stack

| Layer | Technology | Details |
|---|---|---|
| **Frontend** | Next.js 14 (App Router) + React 18 + Tailwind CSS | Responsive SaaS UI with Lucide React icons, real-time message stream, agent timeline trace, and approval management. |
| **Backend** | FastAPI (Python 3.10+) | High-performance async REST API, native Pydantic validation, and OpenAPI documentation at `/docs`. |
| **Agent Framework** | LangGraph + LangChain Core | Explicit typed state graph (`SupportAgentState`) with conditional edges and safety caps. |
| **Vector DB (RAG)** | ChromaDB | Persistent local vector store with normalized local semantic embeddings and metadata filtering. |
| **Relational Database** | SQLAlchemy 2 + SQLite / PostgreSQL | Six relational tables (`users`, `tickets`, `conversations`, `ticket_assignments`, `knowledge_documents`, `agent_logs`) + `approvals` + `mock_orders`. |
| **LLM & Embeddings** | Google Gemini (via AI Studio) | Structured JSON outputs with deterministic fallback engine ensuring offline demo reliability. |
| **Authentication** | JWT (python-jose) + Bcrypt | Role-Based Access Control (`customer`, `agent`, `admin`) and row-level ticket isolation. |

---

## 3. Directory Structure

```
├── PROJECT_SPEC.md                      # Single source of truth blueprint specification
├── backend/
│   ├── app/
│   │   ├── main.py                      # FastAPI entry point, CORS, startup lifespan
│   │   ├── core/                        # Settings (config.py), JWT & Bcrypt (security.py), logging.py
│   │   ├── db/                          # Database models (models.py), session & seeds (session.py)
│   │   ├── api/                         # Routers: auth, chat, tickets, kb, approvals, metrics, agent
│   │   ├── schemas/                     # Pydantic v2 validation models
│   │   ├── services/                    # llm_service, rag_service, order_service, ticket_service
│   │   └── agents/                      # graph.py, state.py, tools/, nodes/
│   ├── tests/                           # Pytest test suite (11 test cases)
│   ├── scripts/
│   │   └── evaluate_scenarios.py        # Benchmark evaluation script (8 scenarios)
│   ├── requirements.txt                 # Backend Python dependencies
│   ├── .env.example                     # Environment configuration template
│   └── .env                             # Active environment configuration
├── frontend/
│   ├── src/
│   │   ├── app/                         # Next.js App Router pages (/, /chat, /tickets, /admin, etc.)
│   │   ├── components/                  # Navbar, AgentTraceTimeline, etc.
│   │   └── lib/                         # api.ts (typed client), auth.ts (session manager)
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
- Python 3.10+ (tested on Python 3.13)
- Node.js 18+ (tested on Node v24) and npm

### Backend Setup
1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Activate the virtual environment:
   - **Windows**:
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   - **Linux / macOS**:
     ```bash
     source venv/bin/activate
     ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Verify configuration:
   The backend comes pre-configured with a `.env` file pointing to SQLite (`sqlite:///./support_agent.db`).
   *(Optional)* To enable live Google Gemini API calls, set your API key in `backend/.env`:
   ```ini
   GEMINI_API_KEY="your-gemini-api-key-here"
   ```
   *Note: If left empty, the application automatically uses its built-in deterministic heuristic fallback engine.*

5. Start the backend server:
   ```bash
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   FastAPI interactive documentation will be available at: **http://127.0.0.1:8000/docs**

---

### Frontend Setup
1. Open a new terminal and navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install npm dependencies (if not already installed):
   ```bash
   npm install
   ```
3. Start the Next.js development server:
   ```bash
   npm run dev
   ```
4. Open your browser and navigate to: **http://localhost:3000**

---

## 5. Seeded Accounts & Mock Orders

The database initializes automatically on first run with demo accounts:

| Role | Name | Email | Password |
|---|---|---|---|
| **Customer** | John Customer | `customer@example.com` | `customer123` |
| **Agent** | Alex Support | `agent@support.com` | `agent123` |
| **Admin** | Sarah Admin | `admin@support.com` | `admin123` |

### Pre-loaded Mock Orders
- **Order #4821**: Status: `payment_pending`, Amount: `$149.99` (Wireless Headphones).
- **Order #7742**: Status: `shipped`, Tracking: `FEDEX-9284710293` (Bluetooth Keyboard).
- **Order #9103**: Status: `confirmed`, Amount: `$299.00` (Security Hub Kit).

---

## 6. Testing & Evaluation

### Running Pytest Suite
Run the 11-case automated test suite:
```bash
cd backend
python -m pytest tests -v
```
**Test Coverage:**
- `test_scenario_1_payment_unconfirmed`: Verifies mock order status lookup, policy citation, and confidence resolution.
- `test_scenario_2_refund_timeline_rag`: Verifies RAG retrieval of refund policy and autonomous response.
- `test_scenario_3_refund_request_approval`: Verifies sensitive refund triggers human approval record.
- `test_scenario_4_vague_query_clarification`: Verifies clarifying question is returned without guessing.
- `test_scenario_6_urgent_legal_threat`: Verifies urgent priority boosting and human specialist assignment.
- `test_scenario_7_prompt_injection_blocked`: Verifies adversarial jailbreak isolation and quarantine.
- `test_health_check`: Verifies API uptime.
- `test_login_seeded_users`: Verifies JWT issuance for customer, agent, and admin roles.
- `test_customer_registration`: Verifies new user creation.
- `test_customer_ticket_isolation`: Enforces row-level security (customers cannot view other customers' tickets).
- `test_ticket_detail_and_agent_logs`: Verifies agent activity trace logging.

### Running Scenario Evaluation Benchmark
Run the benchmark evaluator:
```bash
python scripts/evaluate_scenarios.py
```
**Benchmark Results:**
- **Total Scenarios**: 8
- **Passed**: 8 / 8 (**100.0%**)
- **Average Turn Latency**: **112.1 ms**

---

## 7. Key Features Demonstrated

1. **Customer Support Chat (`/chat`)**:
   - Live chat feed with streaming status updates.
   - Grounded knowledge base citations rendered directly under AI replies with similarity match percentages.
   - Quick one-click prompt pills for Section 10 blueprint scenarios.
   - "Talk to Human" instant escalation button and "Confirm Resolution" button.

2. **Customer Ticket Tracking (`/tickets`)**:
   - Filter and search tickets by ID, status, and category.
   - Full conversational history for each ticket.

3. **Admin Operations Hub (`/admin`)**:
   - KPI metrics cards: Total Tickets, Open Tickets, AI Resolution Rate (%), Average Confidence, and Average Latency.
   - Full ticket table with multi-attribute filtering (Status, Priority, Category).
   - Detailed ticket view (`/admin/tickets/[id]`) featuring an **Agent Activity Timeline** detailing node latencies, decisions, tools executed, and confidence scores.
   - Staff reply box allowing human support agents to message customers directly.

4. **Sensitive Actions Approval Queue (`/admin/approvals`)**:
   - Prevents AI agents from performing irreversible financial transactions.
   - Supervisors review, approve, or reject refunds and order cancellations with audit notes.

5. **Knowledge Base Manager (`/admin/kb`)**:
   - Ingestion of markdown and text policies into ChromaDB.
   - Live semantic vector search inspector to evaluate chunk similarity scores and retrieval quality.
#   A A I A B L  
 