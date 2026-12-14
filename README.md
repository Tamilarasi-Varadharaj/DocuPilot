# DocuPilot – Enterprise Document Intelligence & Governance Agent

**An Agentic AI-powered platform for intelligent enterprise document management, retrieval, and governance.**

DocuPilot explores how Agentic AI can transform enterprise document management by combining Large Language Models (LLMs), Retrieval-Augmented Generation (RAG), workflow orchestration, and human oversight.

The platform enables users to interact with enterprise documents through natural language, retrieve contextual information, and initiate document-related workflows while maintaining control over sensitive operations through a Human-in-the-Loop (HITL) approval mechanism.

## Key Features

### 1. Agentic AI Workflow
- Uses LangGraph to orchestrate multi-step agent workflows.
- Interprets user requests and determines the appropriate actions.
- Uses application tools to interact with document and governance data.
- Maintains conversation state across interactions.

### 2. Intelligent Document Retrieval (RAG)
- Natural-language document search.
- Context-aware retrieval using OpenAI embeddings.
- FAISS-based vector indexing.
- Retrieval of relevant document content to support grounded responses.

### 3. Human-in-the-Loop Approval
- Implements approval checkpoints using LangGraph.
- Pauses workflows when human authorization is required.
- Allows authorized users to approve or reject pending actions.
- Resumes the workflow based on the approval decision.
- Supports controlled execution of sensitive document operations.

### 4. Enterprise Document Governance
- Document metadata and ownership management.
- Document version and status tracking.
- Retention policy information.
- Legal-hold considerations.
- Active and archived document repositories.
- Archive request workflows.

### 5. Auditability
- Records document-related activities.
- Maintains audit information for governance operations.
- Supports traceability of workflow decisions and actions.

### 6. Multiple User Interfaces
- Next.js web application for interactive user workflows.
- Streamlit interface for an additional application experience.
- FastAPI backend connecting the user interfaces with the agent and application services.

## Technology Stack

| Layer | Technology |
|---|---|
| Programming Language | Python |
| Backend API | FastAPI |
| Agent Orchestration | LangGraph |
| LLM | OpenAI |
| LLM Integration | LangChain |
| Embeddings | OpenAI Embeddings |
| Vector Database | FAISS |
| Document Processing | PyPDF, python-docx |
| Database | SQLite |
| Frontend | Next.js, React, TypeScript |
| Additional UI | Streamlit |
| Testing | Pytest |

## Architecture

```text
                     USER
                       |
             +---------+---------+
             |                   |
        Next.js UI          Streamlit UI
             |                   |
             +---------+---------+
                       |
                    FastAPI
                       |
                LangGraph Agent
                       |
          +------------+------------+
          |            |            |
      RAG Engine    App Tools    HITL Approval
          |            |            |
       FAISS       SQLite       Human Review
          |            |            |
          +------------+------------+
                       |
             Document Repository
                       |
              Audit & Governance
```

### Human-in-the-Loop Workflow

DocuPilot uses a controlled approval mechanism to ensure that sensitive operations are not executed without human oversight.

1. A user submits a natural-language request.
2. The agent interprets the request and initiates the relevant workflow.
3. The workflow reaches an approval checkpoint when authorization is required.
4. Execution pauses while awaiting a human decision.
5. An authorized user reviews and approves or rejects the pending action.
6. LangGraph resumes the workflow based on the decision.
7. The resulting activity can be recorded for traceability.

This approach demonstrates controlled agent autonomy rather than unrestricted AI-driven execution.

## MCP Integration – Future Enhancement

The project structure includes a placeholder for a future Model Context Protocol (MCP) server implementation using FastMCP.

The following capabilities are planned:
- Expose document operations through MCP tools.
- Enable standardized tool communication.
- Integrate MCP-based tools with the LangGraph agent.

**MCP integration is not currently implemented or connected to the active agent workflow.** It is part of the planned architecture roadmap.

## Demo Environment

DocuPilot includes synthetic demonstration users and sample documents to explore application workflows.

### Demo Users

| User ID | Name | Role | Department |
|---|---|---|---|
| U001 | Admin User | Admin | IT |
| U002 | Meera Iyer | Records Manager | Legal |
| U003 | Rahul Menon | Employee | Finance |
| U004 | Kavya Rao | Employee | HR |
| U005 | Arun Kumar | Employee | Engineering |

These identities are provided for demonstration purposes and are not production authentication credentials.

### Sample Document Scenarios

The synthetic document repository includes examples covering:
- Vendor agreements and contract versions.
- Document status and ownership.
- Retention periods.
- Legal-hold scenarios.
- Active and archived documents.
- Document archival eligibility.

## Project Structure

```text
DocuPilot/
├── README.md
└── docupilot/
    ├── docupilot/
    │   ├── agent/
    │   ├── approval/
    │   ├── mcp_server/
    │   ├── observability/
    │   ├── rag/
    │   ├── tools/
    │   ├── api.py
    │   ├── config.py
    │   ├── db.py
    │   └── seed_data.py
    ├── data/
    │   ├── repository/
    │   │   ├── active/
    │   │   └── archived/
    │   ├── index/
    │   └── uploads/
    ├── scripts/
    ├── tests/
    ├── ui/
    ├── web/
    ├── requirements.txt
    ├── .env.example
    └── .gitignore
```

## Getting Started

### Prerequisites

- Python 3.11 or later
- Node.js and npm
- OpenAI API key
- Git

### 1. Clone the Repository

```bash
git clone <your-repository-url>
cd DocuPilot
```

### 2. Set Up the Python Environment

```bash
cd docupilot

python -m venv .venv
```

Activate the environment.

**macOS / Linux**

```bash
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env`.

Configure the following values:

```env
OPENAI_API_KEY=your_openai_api_key_here
CHAT_MODEL=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small
LOG_LEVEL=INFO
```

Replace the placeholder with your own OpenAI API key.

**Never commit your actual `.env` file or API keys to GitHub.**

### 4. Initialize the Demo Data

```bash
python -m docupilot.seed_data
```

This initializes the local SQLite database and populates the synthetic demonstration users and documents.

### 5. Start the FastAPI Backend

```bash
uvicorn docupilot.api:app --reload --port 8000
```

Backend health endpoint:

`http://localhost:8000/api/health`

### 6. Start the Next.js Frontend

Open a separate terminal:

```bash
cd docupilot/web
npm install
```

Create `.env.local` using `.env.local.example` and configure:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Start the development server:

```bash
npm run dev
```

Open the application:

`http://localhost:3000`

### 7. Run the Streamlit Interface (Optional)

From the `docupilot` directory, with the Python environment activated:

```bash
streamlit run ui/app.py
```

## API Overview

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Backend health and configuration status |
| `/api/users` | GET | Retrieve demonstration users |
| `/api/chat` | POST | Submit an agent conversation |
| `/api/approval` | POST | Submit an approval decision |
| `/api/threads/{thread_id}` | GET | Retrieve conversation thread information |
| `/api/documents` | GET | Retrieve documents |
| `/api/audit` | GET | Retrieve audit records |
| `/api/archive-requests` | GET | Retrieve archive requests |
| `/api/index` | POST | Build or refresh the document index |

## Security Considerations

DocuPilot is a development and demonstration project.

- API keys are managed through environment variables.
- Local databases and generated vector indexes are not committed.
- Demo user identities are intended for local testing.
- The current user-identification mechanism is not a substitute for production authentication.
- Production deployment would require stronger authentication and authorization, secure secret management, monitoring, and additional data protection controls.

## Roadmap

Planned enhancements include:

- MCP-based tool integration using FastMCP.
- Expanded document governance capabilities.
- Additional agent workflows and specialized document operations.
- Enhanced observability and workflow monitoring.
- Stronger production-grade security and deployment architecture.

## Project Vision

DocuPilot demonstrates how Agentic AI can be applied to real-world enterprise document management challenges.

Rather than limiting AI to document question-answering, the project explores how intelligent agents can retrieve information, interact with application tools, coordinate workflows, and request human authorization before sensitive actions.

**The goal is to build a practical, governed, and extensible Agentic AI platform for enterprise document-centric operations.**

---

**Built as an Agentic AI engineering portfolio project.**