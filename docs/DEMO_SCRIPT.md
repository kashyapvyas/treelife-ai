# 7-minute Interview Demo Script

## Opening - 30 seconds

> I kept the UI intentionally thin. n8n is the orchestration layer for both tasks. Task 1 uses an LLM-native semantic translation agent. Task 2 moves document memory outside the chat and exposes selective context back to Claude/ChatGPT through MCP.

## Task 1 - 2.5 minutes

1. Open Streamlit -> Task 1.
2. Click **Use Demo CRM** -> **Connect Demo CRM**.
3. Say:

> This dataset is intentionally wrong by textbook CRM standards: owner_id is blank, actual-looking ownership is hand typed elsewhere, the same person appears under multiple names, and Dead Leads are technically active.

4. Ask: `How many open deals does Garima own?`
5. Point to the answer's **Interpretation** section.
6. Ask: `How many open deals does Garimaa own?`

Explain:

> There is no hardcoded owner map or typo rule. The prompt tells the LLM to treat field names as hypotheses, infer the client's usage from evidence, and avoid returning zero until plausible alternatives have been investigated.

7. Optionally show **Upload CSV/XLSX** and **REST CRM** modes.

## Task 2 - 3 minutes

1. Open Task 2.
2. Upload the four files from `sample_data/task2`.
3. Say:

> Upload is a workspace operation, not a chat operation. n8n hashes, extracts and indexes the files once. Re-uploading identical content is deduplicated.

4. Run the retrieval preview query:

`Compare payment terms across the agreement, pricing and scope documents`

5. Point to the full-workspace vs retrieved-context estimate.
6. Show the MCP Production URL.
7. In Claude, enable the Treelife connector and use the workspace ID.
8. Ask: `What payment terms apply across this workspace?`
9. Start a **new Claude chat**. Do not upload files. Use the same workspace ID and ask:

`Which document conflicts with the agreed payment terms?`

Expected: Pricing.xlsx says Net 30 while the governing Master Agreement and other documents say Net 45.

10. Ask:

`Create a corrected version of Pricing.xlsx based on the governing agreement.`

Expected MCP patch: `Commercial!B2: Net 30 -> Net 45`.

## Safety close - 1 minute

> The LLM decides what should change, but it never regenerates the Excel/Word binary. The safe-edit workflow validates the old value, copies the original, performs a targeted deterministic change, saves a new version and reopens it. Macro files are deliberately not edited in this demo.

> The important Task 2 idea is not that I increased the model context limit. I moved workspace memory outside the model and hydrate each interaction with only the required evidence. That also survives a completely new Claude/ChatGPT conversation.
