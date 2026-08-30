# Setup Checklist

Use this as the literal sequence while preparing the demo.

- [ ] Install Docker Desktop.
- [ ] Unzip the repository and open a terminal in the project folder.
- [ ] Run `cp .env.example .env`.
- [ ] Run `docker compose up --build -d`.
- [ ] Open `http://localhost:5678` and create the local n8n owner account.
- [ ] Import all eight JSON files from `n8n/` in the order listed in README.
- [ ] In Task 1 workflow, add an OpenAI credential to `OpenAI Chat Model` (or replace it with your preferred model node).
- [ ] Publish/activate Task 1 and Task 2 UI backend workflows.
- [ ] Publish/activate the five Task 2 tool workflows.
- [ ] In the Task 2 MCP workflow, select the corresponding imported tool workflow in each `Call n8n Workflow Tool` node.
- [ ] Publish the MCP workflow.
- [ ] Open `http://localhost:8501` and test Task 1 using Demo CRM.
- [ ] Upload `sample_data/task2/*` through Task 2 and run the retrieval preview.
- [ ] Make n8n public over HTTPS (VPS/reverse proxy or temporary trusted tunnel).
- [ ] Copy the MCP Trigger **Production URL** into Claude's custom connector setup.
- [ ] Use the workspace ID shown in Streamlit and run the Task 2 demo sequence.
- [ ] Before sharing with evaluators, add MCP authentication and do not use real secrets in the REST-demo form.
