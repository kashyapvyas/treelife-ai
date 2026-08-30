# n8n Workflow Import Order

Import and activate/publish in this order:

1. `01_task1_backend.json`
2. `02_task2_ui_backend.json`
3. `03a_task2_tool_list_files.json`
4. `03b_task2_tool_search_workspace.json`
5. `03c_task2_tool_remember_finding.json`
6. `03d_task2_tool_search_memory.json`
7. `03e_task2_tool_safe_edit.json`
8. `03_task2_mcp_server.json`

After importing #8, select the matching imported subworkflow in each **Call n8n Workflow Tool** node because your n8n instance generates new workflow IDs during import.

Task 1 requires a chat-model credential. Task 2 does not require another backend LLM API call: Claude/ChatGPT is the reasoning model and n8n exposes deterministic workspace tools through MCP.

The Task 2 HTTP nodes use `http://workspace-service:8000`, which assumes the included Docker Compose network. If you deploy the workspace service elsewhere, replace this base URL in `02_*` and `03a` through `03e` workflows.
