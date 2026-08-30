# Suggested Submission

Submit:

1. Public Streamlit demo URL
2. Public GitHub repository containing this project
3. Short README architecture explanation
4. A 3-5 minute screen recording as backup

## What to emphasize

### Task 1

- Same LLM prompt can reason over different client schemas.
- No hardcoded business map is used in the demo.
- The raw data can arrive from demo rows, CSV/XLSX or generic REST.
- Zero-result safety is prompt-driven: before returning zero, the agent considers visible aliases/alternate fields/status conventions.

### Task 2

- Files are workspace assets, not chat attachments.
- SHA256 prevents repeat ingestion of identical files.
- Native Claude/ChatGPT receives only retrieved evidence through n8n MCP tools.
- A new conversation can access the same workspace ID.
- Optional durable findings preserve explicit workspace conclusions across chats.
- Safe edits are deterministic/versioned and do not ask the LLM to regenerate Office binaries.

## Intentional MVP limitations

- Task 1 demo storage is for small datasets; production should use tenant-scoped persistent DB/API adapters and targeted queries rather than sending hundreds of raw rows to the model.
- Task 2 demo retrieval is lexical FTS to avoid another paid API. Production should use hybrid keyword + vector retrieval and reranking for more semantic recall.
- MCP auth is left as a deployment step because credentials/auth objects cannot be safely embedded in exported workflow JSON.
- Safe editing supports XLSX and DOCX. Macro-enabled Excel is read-only by design.
