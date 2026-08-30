import json
import os
import uuid
from pathlib import Path
from urllib.parse import quote

import requests
import streamlit as st

st.set_page_config(page_title="Treelife AI Assessment", page_icon="🧠", layout="wide")


def setting(name: str, default: str = "") -> str:
    value = os.getenv(name, "")
    if value:
        return value
    try:
        value = st.secrets[name]
    except Exception:
        value = default
    return str(value)


def n8n_base() -> str:
    return setting("N8N_BASE_URL").rstrip("/")


def n8n_public() -> str:
    return setting("N8N_PUBLIC_URL", n8n_base()).rstrip("/")


def webhook(path: str, public: bool = False) -> str:
    base = n8n_public() if public else n8n_base()
    if not base:
        raise RuntimeError("N8N_BASE_URL is not configured.")
    return f"{base}/webhook/{path.lstrip('/')}"


def post_json(path: str, payload: dict, timeout: int = 180):
    r = requests.post(webhook(path), json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()


def new_task1():
    st.session_state.task1_workspace_id = f"crm_{uuid.uuid4().hex[:10]}"
    st.session_state.task1_session_id = f"chat_{uuid.uuid4().hex[:10]}"
    st.session_state.task1_connected = False
    st.session_state.task1_source = None
    st.session_state.task1_messages = []


def new_task2():
    st.session_state.task2_workspace_id = f"ws_{uuid.uuid4().hex[:10]}"
    st.session_state.task2_last_files = None
    st.session_state.task2_last_search = None


if "task1_workspace_id" not in st.session_state:
    new_task1()
if "task2_workspace_id" not in st.session_state:
    new_task2()

st.title("Treelife AI — Technical Assessment")
st.caption("Thin UI. n8n owns orchestration, agents, retrieval, MCP tools and file actions.")

with st.sidebar:
    st.subheader("Environment")
    if n8n_base():
        st.success("n8n backend configured")
    else:
        st.error("Set N8N_BASE_URL")
    st.caption("Task 1 workspace")
    st.code(st.session_state.task1_workspace_id, language=None)
    st.caption("Task 2 workspace")
    st.code(st.session_state.task2_workspace_id, language=None)
    if st.button("Reset Task 1", use_container_width=True):
        new_task1(); st.rerun()
    if st.button("Create new Task 2 workspace", use_container_width=True):
        new_task2(); st.rerun()


task1, task2 = st.tabs(["Task 1 · Business Data", "Task 2 · Persistent AI Workspace"])

with task1:
    st.header("Semantic Business Data Translation Layer")
    st.write(
        "Connect a demo CRM, upload a CRM export, or point at a REST endpoint. "
        "The n8n LLM agent receives the raw client data and dynamically interprets the user's business language."
    )
    mode = st.radio("Choose data source", ["Use Demo CRM", "Upload CSV / XLSX", "Connect REST CRM"], horizontal=True)

    if mode == "Use Demo CRM":
        st.info("The demo is deliberately messy: owner_id is empty, owner names vary, and Dead Leads still have status=active.")
        if st.button("Connect Demo CRM", type="primary"):
            try:
                result = post_json("treelife-task1/demo", {"workspace_id": st.session_state.task1_workspace_id})
                st.session_state.task1_connected = bool(result.get("ok"))
                st.session_state.task1_source = result.get("source_name", "Demo CRM")
                st.success(f"Connected · {result.get('row_count', '?')} rows")
            except Exception as exc:
                st.error(f"n8n error: {exc}")

    elif mode == "Upload CSV / XLSX":
        f = st.file_uploader("Upload a CRM/business-data export", type=["csv", "xlsx"], key="task1_upload")
        if f and st.button("Upload to n8n", type="primary"):
            ext = Path(f.name).suffix.lower()
            path = "treelife-task1/upload-csv" if ext == ".csv" else "treelife-task1/upload-xlsx"
            mime = "text/csv" if ext == ".csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            try:
                r = requests.post(
                    webhook(path),
                    data={"workspace_id": st.session_state.task1_workspace_id, "filename": f.name},
                    files={"data": (f.name, f.getvalue(), mime)},
                    timeout=180,
                )
                r.raise_for_status(); result = r.json()
                st.session_state.task1_connected = bool(result.get("ok"))
                st.session_state.task1_source = result.get("source_name", f.name)
                st.success(f"Connected · {result.get('row_count', '?')} rows")
                if result.get("truncated"):
                    st.warning("Demo backend kept the first 250 rows.")
            except Exception as exc:
                st.error(f"Upload failed: {exc}")

    else:
        st.warning("Demo connector: REST GET returning JSON. For real deployment, store OAuth/API credentials in n8n Credentials rather than sending tokens through the UI.")
        api_url = st.text_input("REST GET endpoint", placeholder="https://api.example.com/v1/deals")
        api_token = st.text_input("Bearer token", type="password")
        label = st.text_input("Source name", value="Connected REST CRM")
        if st.button("Connect REST CRM", type="primary", disabled=not api_url):
            try:
                result = post_json("treelife-task1/connect-rest", {
                    "workspace_id": st.session_state.task1_workspace_id,
                    "api_url": api_url,
                    "api_token": api_token,
                    "source_name": label,
                })
                st.session_state.task1_connected = bool(result.get("ok"))
                st.session_state.task1_source = result.get("source_name", label)
                st.success(f"Connected · {result.get('row_count', '?')} rows")
            except Exception as exc:
                st.error(f"Connection failed: {exc}")

    st.divider()
    st.subheader("Chat with business data")
    if not st.session_state.task1_connected:
        st.info("Connect a source above first.")
    else:
        st.success(f"Source ready: {st.session_state.task1_source}")
        for msg in st.session_state.task1_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
        q = st.chat_input("Ask: How many open deals does Garima own?", key="task1_chat")
        if q:
            st.session_state.task1_messages.append({"role": "user", "content": q})
            with st.chat_message("user"): st.markdown(q)
            with st.chat_message("assistant"):
                try:
                    with st.spinner("n8n LLM agent is interpreting the CRM..."):
                        result = post_json("treelife-task1/chat", {
                            "workspace_id": st.session_state.task1_workspace_id,
                            "session_id": st.session_state.task1_session_id,
                            "question": q,
                        }, 240)
                    answer = result.get("answer") or result.get("output") or json.dumps(result, indent=2)
                    st.markdown(answer)
                except Exception as exc:
                    answer = f"Backend error: {exc}"; st.error(answer)
            st.session_state.task1_messages.append({"role": "assistant", "content": answer})
        with st.expander("Demo questions"):
            st.markdown("""
- How many open deals does Garima own?
- What is Garima's total open pipeline value?
- How many dead opportunities does Garima have?
- How many open deals does Garimaa own?
- What priority opportunities does Ishan handle?
""")

with task2:
    st.header("Persistent Claude / ChatGPT Workspace")
    st.write(
        "Upload documents once. n8n stores and indexes them outside the chat. Claude/ChatGPT then uses n8n MCP tools to fetch only relevant evidence, even from a new chat."
    )

    left, right = st.columns([1.25, 1])
    with left:
        st.subheader("1. Upload workspace once")
        st.caption(f"Workspace ID: {st.session_state.task2_workspace_id}")
        files = st.file_uploader(
            "Documents",
            type=["pdf", "docx", "xlsx", "csv", "txt", "md", "json"],
            accept_multiple_files=True,
            key="task2_upload",
        )
        if files and st.button("Process files through n8n", type="primary"):
            progress = st.progress(0)
            for idx, f in enumerate(files, start=1):
                try:
                    r = requests.post(
                        webhook("treelife-task2/upload"),
                        data={"workspace_id": st.session_state.task2_workspace_id},
                        files={"file": (f.name, f.getvalue(), f.type or "application/octet-stream")},
                        timeout=240,
                    )
                    r.raise_for_status(); result = r.json()
                    if result.get("deduplicated"):
                        st.info(f"{f.name}: already indexed — reused existing copy")
                    else:
                        st.success(f"{f.name}: indexed {result.get('chunk_count', '?')} chunks")
                except Exception as exc:
                    st.error(f"{f.name}: {exc}")
                progress.progress(idx / len(files))
            st.session_state.task2_last_files = None

        if st.button("Refresh workspace files"):
            try:
                st.session_state.task2_last_files = post_json("treelife-task2/list", {"workspace_id": st.session_state.task2_workspace_id})
            except Exception as exc:
                st.error(str(exc))

        if st.session_state.task2_last_files:
            data = st.session_state.task2_last_files
            rows = data.get("files", [])
            if rows:
                st.dataframe(rows, use_container_width=True, hide_index=True)
            else:
                st.info("No files indexed yet.")
            versions = data.get("versions", [])
            if versions:
                st.markdown("**Generated safe versions**")
                workspace_base = setting(
                    "WORKSPACE_BASE_URL",
                    "https://treelife-ai.onrender.com"
                ).rstrip("/")
                for v in versions:
                    name = v.get("version_filename")
                    url = (
                        f"{workspace_base}/download/"
                        f"{quote(st.session_state.task2_workspace_id)}/"
                        f"{quote(name)}"
                    )
                    st.markdown(f"- [{name}]({url})")

    with right:
        st.subheader("2. Verify selective retrieval")
        rq = st.text_input("Retrieval question", value="Compare payment terms across the agreement, pricing and scope documents")
        target = st.text_input("Optional exact filename", placeholder="Pricing.xlsx")
        top_k = st.slider("Maximum chunks returned", 2, 12, 6)
        if st.button("Preview what n8n would send to the model"):
            try:
                result = post_json("treelife-task2/search", {
                    "workspace_id": st.session_state.task2_workspace_id,
                    "query": rq,
                    "filename": target,
                    "top_k": top_k,
                })
                st.session_state.task2_last_search = result
            except Exception as exc:
                st.error(str(exc))

        result = st.session_state.task2_last_search
        if result:
            m = result.get("metrics", {})
            a, b, c = st.columns(3)
            a.metric("Full workspace", f"~{m.get('estimated_full_workspace_tokens', 0):,} tokens")
            b.metric("Retrieved", f"~{m.get('estimated_retrieved_context_tokens', 0):,} tokens")
            c.metric("Context avoided", f"{m.get('estimated_context_reduction_percent', 0)}%")
            for hit in result.get("results", []):
                with st.expander(f"{hit.get('filename')} · {hit.get('locator')}"):
                    st.text(hit.get("content", ""))

    st.divider()
    st.subheader("3. Continue in Claude / ChatGPT")
    mcp = setting("TASK2_MCP_URL")
    if mcp:
        st.code(mcp, language=None)
    else:
        st.info("After importing/publishing the MCP workflow in n8n, paste its Production MCP URL into TASK2_MCP_URL to display it here.")

    starter = f"""Use the Treelife Workspace tools with workspace_id `{st.session_state.task2_workspace_id}`.
For document questions, search the workspace rather than asking me to upload documents again.
Retrieve only the evidence needed for the current question. If I refer to conclusions from an older chat, search workspace memory.
Only save concise, verified durable conclusions to workspace memory.
Before editing XLSX/DOCX, retrieve supporting evidence first, then use the safe edit tool so the original file remains untouched."""
    st.markdown("**Starter instruction to paste once in the native chat:**")
    st.code(starter, language=None)
    with st.expander("Task 2 demo sequence"):
        st.markdown("""
1. Upload `Master_Agreement.pdf`, `Pricing.xlsx`, `Scope.docx` once here.
2. In Claude/ChatGPT: **What payment terms apply across this workspace?**
3. Start a **new chat**, provide the same workspace ID, and ask: **Which document conflicts with the agreed payment terms?**
4. Ask: **Create a corrected version of Pricing.xlsx based on the agreement.**
5. Return here and refresh files to download the generated version.
""")
