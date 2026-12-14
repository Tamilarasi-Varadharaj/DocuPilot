# DocuPilot — Enterprise Document Intelligence & Governance Agent

DocuPilot is an AI-powered document intelligence and governance platform designed to help enterprise teams search, validate, manage, retrieve, and archive business documents through natural language interactions.

It combines agentic AI orchestration, Retrieval-Augmented Generation (RAG), deterministic Python tools, and human-in-the-loop approval workflows to support controlled document lifecycle management.

## Key Features

- **Intelligent document search:** Find relevant documents using natural language.
- **RAG-based document intelligence:** Retrieve contextual information from indexed documents.
- **Metadata validation:** Identify documents with missing or invalid metadata.
- **Duplicate detection:** Detect duplicate documents in the repository.
- **Document lifecycle management:** Identify archival eligibility and manage archival workflows.
- **Human-in-the-loop approvals:** Require explicit approval before sensitive operations.
- **Document retrieval:** Retrieve archived documents when required.
- **Access control:** Apply role-based document visibility.
- **Audit logging:** Track document-related activities and agent actions.
- **Agent observability:** Inspect execution traces and workflow decisions.

## Architecture

```text
                 User
                  |
          Next.js Web UI
                  |
              FastAPI
                  |
          LangGraph Agent
                  |
       Intent and Workflow Routing
                  |
       +----------+-----------+
       |          |           |
   RAG Search  Python Tools  MCP Server
       |          |           |
    FAISS     Governance   Tool Services
       |       Operations
       +----------+-----------+
                  |
          SQLite Persistence
                  |
       Human Approval Workflow
                  |
            Audit Trail
```

## Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Agent orchestration | LangGraph |
| LLM | OpenAI API |
| RAG | LangChain, FAISS |
| Embeddings | OpenAI Embeddings |
| MCP | FastMCP |
| Database | SQLite |
| Frontend | Next.js, React, TypeScript |
| Alternative UI | Streamlit |
| Testing | Pytest |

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
    │   └── tools/
    ├── data/
    │   └── repository/
    ├── scripts/
    ├── tests/
    ├── ui/
    ├── web/
    ├── requirements.txt
    └── .env.example
```

## Prerequisites

- Python 3.11 or later
- Node.js and npm
- OpenAI API key
- Git

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/DocuPilot.git
cd DocuPilot
```

### 2. Configure the Python backend

```bash
cd docupilot

python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Add your OpenAI API key to `.env`:

```env
OPENAI_API_KEY=your_openai_api_key
CHAT_MODEL=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small
LOG_LEVEL=INFO
```

### 3. Start the FastAPI backend

From the `docupilot` directory:

```bash
uvicorn docupilot.api:app --reload --port 8000
```

API documentation:

http://localhost:8000/docs

### 4. Configure the frontend

Open a second terminal:

```bash
cd DocuPilot/docupilot/web

npm install
cp .env.local.example .env.local
```

### 5. Start the Next.js frontend

```bash
npm run dev
```

Open:

http://localhost:3000

### 6. Run the Streamlit interface (optional)

From the backend project directory, activate the Python virtual environment and run:

```bash
streamlit run ui/app.py
```

## API Health Check

```text
GET http://localhost:8000/api/health
```

## Example Use Cases

- Find the latest approved vendor agreement for Project Apollo.
- Identify contracts missing mandatory metadata.
- Detect duplicate documents in Project Helios.
- Identify documents eligible for archival.
- Request archival of selected documents.
- Retrieve previously archived contracts.

## Security and Governance

DocuPilot demonstrates several enterprise-oriented design principles:

- Environment-based API key configuration.
- Role-aware document visibility.
- Explicit approval workflows for controlled operations.
- Document activity and audit logging.
- Separation of AI reasoning from deterministic business operations.

**Note:** This is a portfolio and demonstration project. Its authentication, authorization, and operational controls should undergo security review before production deployment.

## Project Status

Developed as an exploration of agentic AI applications for enterprise document management, governance, and lifecycle automation.

## License

To be determined.