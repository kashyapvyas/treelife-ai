# Architecture

## Task 1 - semantic business data translation

```mermaid
flowchart LR
    U[User] --> UI[Streamlit]
    UI -->|demo / upload / REST| W1[n8n Source Webhook]
    W1 --> S[(Demo workspace data)]
    UI -->|question + workspace ID| CHAT[n8n Chat Webhook]
    CHAT --> LOAD[Load connected raw rows]
    LOAD --> A[LLM Semantic Agent]
    M[OpenAI / Claude model] --> A
    A -->|answer + interpretation + confidence| UI
```

Design principle: the application does not define `owner`, `open`, `lost`, aliases, or priority. The LLM prompt makes those concepts hypotheses to be inferred from the connected client's actual rows.

The demo uses n8n workflow-persistent small-data storage for speed. Production should replace that with a proper tenant-scoped database and generic CRM/MCP adapters while retaining the same agent contract.

## Task 2 - persistent workspace behind native chat

```mermaid
flowchart TB
    UI[Streamlit Workspace Setup] -->|file once| IN[n8n Ingestion Webhook]
    IN --> WS[Workspace Service]
    WS --> HASH[SHA256 dedupe]
    HASH --> FS[(Original files)]
    HASH --> IDX[(SQLite metadata + FTS chunks)]
    WS --> MEM[(Durable verified findings)]

    C[Claude / ChatGPT] <-->|remote MCP| MCP[n8n MCP Server Trigger]
    MCP --> LIST[List Workspace Files]
    MCP --> SEARCH[Search Workspace]
    MCP --> REM[Remember Finding]
    MCP --> SM[Search Workspace Memory]
    MCP --> EDIT[Safe Edit Document]

    LIST --> WS
    SEARCH --> WS
    REM --> WS
    SM --> WS
    EDIT --> WS
    WS --> V[(Versioned XLSX/DOCX)]
```

### Context lifecycle

```mermaid
sequenceDiagram
    participant User
    participant UI as Streamlit
    participant N as n8n
    participant W as Workspace
    participant C as Claude/ChatGPT

    User->>UI: Upload 30/50 documents once
    UI->>N: multipart upload
    N->>W: store, hash, extract, index
    W-->>N: workspace ready

    User->>C: Ask a document question
    C->>N: MCP Search Workspace
    N->>W: query + optional filename
    W-->>N: only top relevant chunks
    N-->>C: evidence + source locators
    C-->>User: answer

    User->>C: Start a new chat
    C->>N: same workspace ID + new query
    N->>W: reuse persistent workspace
    W-->>N: relevant chunks only
    N-->>C: context without re-upload
```

### Safe edit lifecycle

```mermaid
flowchart LR
    C[Claude / ChatGPT] -->|structured patch| N[n8n]
    N --> S[Workspace Service]
    S --> COPY[Copy original]
    COPY --> PRE[Validate expected old value/text]
    PRE --> PATCH[Apply targeted deterministic edit]
    PATCH --> VAL[Reopen and validate]
    VAL --> VER[Save versioned copy]
```
