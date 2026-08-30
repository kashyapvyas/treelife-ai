Treelife AI Technical Assessment

This repository contains my working implementation for both mandatory Treelife AI technical assessment tasks.


Streamlit Community Cloud - thin public UI for Task 1 and Task 2 workspace setup

n8n Cloud - orchestration, LLM agent workflows, webhooks and MCP server

Render - persistent-workspace service for file ingestion, extraction, search and safe Office-file editing

OpenAI API - Task 1 semantic business-data reasoning

Claude Chat - native conversational interface for Task 2 through the n8n MCP connector

GitHub - source code and deployment source

Repository: https://github.com/kashyapvyas/treelife-ai
Render workspace service: https://treelife-ai.onrender.com
n8n Cloud instance: https://kashyapn8n.app.n8n.cloud
Streamlit demo: https://kashyapvyas-treelife-ai-streamlitapp-mfhl4i.streamlit.app/



Task 1 - Semantic Business Data Translation Layer

I built a thin Streamlit interface backed by n8n. Business data can come from:

the included messy CRM demo dataset

CSV

XLSX

a generic REST CRM/API source

The raw records and the user's natural-language business question are sent to an LLM agent in n8n.

The important design choice is that I did not hardcode business mappings such as:

owner = Assigned_To
open = folder != Dead Leads
Garima S = Garima

Instead, the agent is instructed to inspect the actual data and infer the client's business semantics dynamically.

The demo data intentionally includes:

empty official owner_id values

ownership stored in Assigned_To

variants such as Garima, Garima S, and Garima Sharma

records with status=active that are actually stored in the Dead Leads folder

messy real-world terminology

Example question:

How many open deals does Garima own?

Expected answer:

7 open deals

The system infers that the Garima variants refer to the same owner and that deals in Dead Leads should not be considered open.

Task 2 - Persistent Enterprise AI Workspace

I built a workspace architecture where files are uploaded once and stored outside the model conversation.

The flow is:

Upload files once
      |
      v
Streamlit
      |
      v
n8n
      |
      v
Render Workspace Service
      |
      +--> hash / deduplicate
      +--> extract text and spreadsheet content
      +--> chunk and index
      +--> store workspace files
      +--> store durable findings
      +--> create safe edited versions

Claude Chat
      |
      v
n8n MCP Server
      |
      +--> List Workspace Files
      +--> Search Workspace
      +--> Remember Finding
      +--> Search Workspace Memory
      +--> Safe Edit Document
      |
      v
Render Workspace Service

The model's context window is not increased. Instead, only the relevant evidence for the current question is retrieved and passed back to Claude.

This allows me to start a completely new Claude conversation, provide the same workspace_id, and continue using the same files without uploading them again.

2. Final deployed architecture

                          USER
                           |
                 +---------+---------+
                 |                   |
              TASK 1               TASK 2
                 |                   |
            Streamlit            Streamlit
                 |              upload/setup
                 v                   |
                n8n                  v
                 |                  n8n
          CRM Semantic Agent         |
                 |                   v
             OpenAI API       Render Workspace
                 |                   |
                 v                   v
         Business answer        n8n MCP tools
                                     |
                                     v
                                 Claude Chat

The UI is intentionally thin. n8n is the main orchestration layer.

3. Repository structure

treelife-ai/
├── README.md
├── docker-compose.yml                 # optional local alternative
├── .env.example
│
├── streamlit/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── workspace_service/
│   ├── app.py
│   ├── engine.py
│   ├── requirements.txt
│   ├── .python-version               # Python 3.12 for Render
│   └── Dockerfile
│
├── n8n/
│   ├── 01_task1_backend.json
│   ├── 02_task2_ui_backend.json
│   ├── 03_task2_mcp_server.json
│   ├── 03a_task2_tool_list_files.json
│   ├── 03b_task2_tool_search_workspace.json
│   ├── 03c_task2_tool_remember_finding.json
│   ├── 03d_task2_tool_search_memory.json
│   └── 03e_task2_tool_safe_edit.json
│
├── sample_data/
│   ├── task1/
│   │   └── demo_crm.csv
│   └── task2/
│       ├── Master_Agreement.pdf
│       ├── Pricing.xlsx
│       ├── Proposal.pdf
│       └── Scope.docx
│
└── docs/

4. Final setup 

Prerequisites

I used:

GitHub account

n8n Cloud account

Render account

Streamlit Community Cloud account

OpenAI API key for Task 1

Normal Claude Chat account for Task 2 MCP testing


5. Deploy the workspace service on Render

5.1 Connect GitHub to Render

In Render:

New +
-> Web Service
-> GitHub
-> select kashyapvyas/treelife-ai

Render service settings:

Setting

Value

Name

treelife-ai

Runtime

Python

Branch

main

Root Directory

workspace_service

Build Command

pip install -r requirements.txt

Start Command

uvicorn app:app --host 0.0.0.0 --port $PORT



6. Import n8n workflows

In n8n Cloud, import these workflows:

n8n/01_task1_backend.json

n8n/02_task2_ui_backend.json

n8n/03a_task2_tool_list_files.json

n8n/03b_task2_tool_search_workspace.json

n8n/03c_task2_tool_remember_finding.json

n8n/03d_task2_tool_search_memory.json

n8n/03e_task2_tool_safe_edit.json

n8n/03_task2_mcp_server.json

After import, publish the workflows used by the demo.

7. Deploy on Render

https://treelife-ai.onrender.com

Important endpoints:

POST /ingest
GET  /files
POST /search
POST /notes/save
POST /notes/search
POST /edit
GET  /download/{workspace_id}/{filename}

8. Task 2 UI backend setup

In Treelife Task 2 - Workspace UI Backend, configure the HTTP nodes to call Render.

Examples:

https://treelife-ai.onrender.com/ingest
https://treelife-ai.onrender.com/files
https://treelife-ai.onrender.com/search

The search body must be a real JSON object, not a literal JSON.stringify(...) string.

Example body fields:

workspace_id = {{ $json.body.workspace_id }}
query        = {{ $json.body.query }}
filename     = {{ $json.body.filename || '' }}
top_k        = {{ Number($json.body.top_k || 6) }}



9. Configure Task 2 MCP tools

The MCP server exposes five tools:

MCP Tool

Child Workflow

Purpose

List Workspace Files

Treelife Tool - List Workspace Files

List stored files

Search Workspace

Treelife Tool - Search Workspace

Retrieve relevant document evidence

Remember Finding

Treelife Tool - Remember Finding

Save concise durable conclusions

Search Workspace Memory

Treelife Tool - Search Workspace Memory

Retrieve previous findings

Safe Edit Document

Treelife Tool - Safe Edit Document

Produce safe versioned XLSX/DOCX edits

After importing the MCP workflow, I manually re-selected each child workflow because n8n assigns new workflow IDs after import.


11. Configure Claude Chat

Open the main MCP workflow in n8n and copy the Production MCP URL from the MCP Server Trigger.

In normal Claude Chat:

Customize
-> Connectors
-> Add custom connector

Name:

Treelife Workspace

URL:

https://kashyapn8n.app.n8n.cloud/mcp/treelife-workspace

Then enable the connector in the conversation.

Starter prompt:

Use the Treelife Workspace tools with workspace_id `ws_xxxxxxxxxx`.
For document questions, search the workspace rather than asking me to upload files again.
Retrieve only the evidence needed for the current question.
If I refer to conclusions from an older conversation, search workspace memory.
Before editing XLSX/DOCX, retrieve supporting evidence first and use the safe edit tool so the original remains untouched.

12. Deploy Streamlit

Deploy the same GitHub repository through Streamlit Community Cloud.

Settings:

Repository: kashyapvyas/treelife-ai
Branch: main
Main file: streamlit/app.py
Python: 3.12
