import csv
import hashlib
import os
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

ROOT = Path(os.getenv("TREELIFE_DATA_DIR", "/data")).resolve()
DB_PATH = ROOT / "treelife_workspace.sqlite3"
ROOT.mkdir(parents=True, exist_ok=True)

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "our", "my",
    "your", "is", "are", "was", "were", "be", "been", "this", "that", "these", "those", "it",
    "its", "from", "by", "as", "at", "what", "which", "who", "how", "does", "do", "did",
    "can", "could", "should", "would", "about", "across", "against", "into", "than", "then", "me",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_workspace(value: str) -> str:
    value = (value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise ValueError("workspace_id may contain only letters, numbers, _ and -")
    return value


def safe_display_name(name: str) -> str:
    name = Path((name or "document").replace("\\", "/")).name.strip()
    name = re.sub(r"[^A-Za-z0-9._() -]+", "_", name)
    return name[:180] or "document"


def workspace_dir(workspace_id: str) -> Path:
    d = ROOT / "workspaces" / safe_workspace(workspace_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            original_path TEXT NOT NULL,
            extension TEXT,
            char_count INTEGER DEFAULT 0,
            chunk_count INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_files_ws ON files(workspace_id);
        CREATE INDEX IF NOT EXISTS idx_files_hash ON files(workspace_id, sha256);

        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            locator TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_chunks_ws ON chunks(workspace_id);
        CREATE INDEX IF NOT EXISTS idx_chunks_file ON chunks(workspace_id, filename);

        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_notes_ws ON notes(workspace_id);

        CREATE TABLE IF NOT EXISTS versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL,
            source_filename TEXT NOT NULL,
            version_filename TEXT NOT NULL,
            version_path TEXT NOT NULL,
            patch_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_versions_ws ON versions(workspace_id);
        """
    )
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(content, workspace_id UNINDEXED, filename UNINDEXED, chunk_id UNINDEXED)"
        )
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(title, content, workspace_id UNINDEXED, note_id UNINDEXED)"
        )
        conn.commit()
    except sqlite3.OperationalError:
        pass
    return conn


def has_fts(conn: sqlite3.Connection, table: str) -> bool:
    try:
        conn.execute(f"SELECT 1 FROM {table} LIMIT 1")
        return True
    except sqlite3.OperationalError:
        return False


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def extract_pdf(path: Path):
    reader = PdfReader(str(path))
    return [(f"page {i}", page.extract_text() or "") for i, page in enumerate(reader.pages, start=1)]


def extract_docx(path: Path):
    doc = Document(str(path))
    sections = []
    for i, p in enumerate(doc.paragraphs, start=1):
        if p.text.strip():
            sections.append((f"paragraph {i}", p.text))
    for ti, table in enumerate(doc.tables, start=1):
        for ri, row in enumerate(table.rows, start=1):
            vals = [c.text.strip() for c in row.cells]
            if any(vals):
                sections.append((f"table {ti} row {ri}", " | ".join(vals)))
    return sections


def extract_xlsx(path: Path):
    wb = load_workbook(str(path), data_only=False, read_only=True)
    sections = []
    for ws in wb.worksheets:
        lines, start_row, last_row = [], None, None
        for row in ws.iter_rows():
            cells = [f"{cell.coordinate}={cell.value}" for cell in row if cell.value is not None and str(cell.value).strip()]
            if not cells:
                continue
            if start_row is None:
                start_row = row[0].row
            last_row = row[0].row
            lines.append(" | ".join(cells))
            if len(lines) >= 35:
                sections.append((f"sheet {ws.title} rows {start_row}-{last_row}", "\n".join(lines)))
                lines, start_row, last_row = [], None, None
        if lines:
            sections.append((f"sheet {ws.title} rows {start_row}-{last_row}", "\n".join(lines)))
    wb.close()
    return sections


def extract_csv(path: Path):
    sections, batch, start = [], [], 1
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        for i, row in enumerate(reader, start=1):
            batch.append(" | ".join(row))
            if len(batch) >= 50:
                sections.append((f"rows {start}-{i}", "\n".join(batch)))
                batch, start = [], i + 1
    if batch:
        sections.append((f"rows {start}-{start + len(batch) - 1}", "\n".join(batch)))
    return sections


def extract_text(path: Path, extension: str):
    ext = extension.lower()
    if ext == ".pdf":
        return extract_pdf(path)
    if ext == ".docx":
        return extract_docx(path)
    if ext == ".xlsx":
        return extract_xlsx(path)
    if ext == ".csv":
        return extract_csv(path)
    if ext in {".txt", ".md", ".json"}:
        return [("document", path.read_text(encoding="utf-8", errors="replace"))]
    if ext in {".xlsm", ".xlsb"}:
        raise ValueError("Macro-enabled/binary Excel is read-only and not indexed in this demo to avoid accidental corruption.")
    raise ValueError(f"Unsupported file type: {ext}")


def chunk_sections(sections, target: int = 1600, overlap: int = 250):
    chunks = []
    for locator, text in sections:
        text = re.sub(r"\r\n?", "\n", text or "").strip()
        if not text:
            continue
        pos = 0
        while pos < len(text):
            end = min(len(text), pos + target)
            if end < len(text):
                split = max(text.rfind("\n", pos, end), text.rfind(". ", pos, end))
                if split > pos + target // 2:
                    end = split + 1
            piece = text[pos:end].strip()
            if piece:
                chunks.append((locator, piece))
            if end >= len(text):
                break
            pos = max(pos + 1, end - overlap)
    return chunks


def ingest_file(workspace_id: str, incoming_path: Path, display_name: str) -> dict:
    ws = safe_workspace(workspace_id)
    filename = safe_display_name(display_name)
    ext = Path(filename).suffix.lower() or incoming_path.suffix.lower()
    sha = file_sha256(incoming_path)
    conn = connect_db()
    existing = conn.execute(
        "SELECT filename,char_count,chunk_count FROM files WHERE workspace_id=? AND sha256=? ORDER BY created_at DESC LIMIT 1",
        (ws, sha),
    ).fetchone()
    if existing:
        return {
            "ok": True,
            "deduplicated": True,
            "workspace_id": ws,
            "filename": existing["filename"],
            "sha256": sha,
            "char_count": existing["char_count"],
            "chunk_count": existing["chunk_count"],
            "message": "Identical file was already processed; existing index reused.",
        }

    target = workspace_dir(ws) / filename
    # If the same filename changed, preserve old original with a timestamped name.
    if target.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        target.rename(target.with_name(f"{target.stem}_previous_{stamp}{target.suffix}"))
    shutil.copy2(incoming_path, target)

    sections = extract_text(target, ext)
    chunks = chunk_sections(sections)
    char_count = sum(len(text) for _, text in sections)
    created = now_iso()

    old_ids = [r["id"] for r in conn.execute("SELECT id FROM chunks WHERE workspace_id=? AND filename=?", (ws, filename)).fetchall()]
    if has_fts(conn, "chunks_fts"):
        for cid in old_ids:
            conn.execute("DELETE FROM chunks_fts WHERE chunk_id=?", (str(cid),))
    conn.execute("DELETE FROM chunks WHERE workspace_id=? AND filename=?", (ws, filename))
    conn.execute(
        "INSERT INTO files(workspace_id,filename,sha256,original_path,extension,char_count,chunk_count,created_at) VALUES (?,?,?,?,?,?,?,?)",
        (ws, filename, sha, str(target), ext, char_count, len(chunks), created),
    )
    for idx, (locator, content) in enumerate(chunks):
        cur = conn.execute(
            "INSERT INTO chunks(workspace_id,filename,chunk_index,content,locator,created_at) VALUES (?,?,?,?,?,?)",
            (ws, filename, idx, content, locator, created),
        )
        if has_fts(conn, "chunks_fts"):
            conn.execute(
                "INSERT INTO chunks_fts(content,workspace_id,filename,chunk_id) VALUES (?,?,?,?)",
                (content, ws, filename, str(cur.lastrowid)),
            )
    conn.commit()
    return {
        "ok": True,
        "deduplicated": False,
        "workspace_id": ws,
        "filename": filename,
        "sha256": sha,
        "char_count": char_count,
        "chunk_count": len(chunks),
        "message": "File stored and indexed once.",
    }


def query_tokens(query: str):
    toks = re.findall(r"[A-Za-z0-9]{2,}", (query or "").lower())
    return list(dict.fromkeys(t for t in toks if t not in STOPWORDS))[:18]


def fallback_search(conn, ws: str, query: str, filename: Optional[str], top_k: int):
    params = [ws]
    sql = "SELECT id,filename,chunk_index,content,locator FROM chunks WHERE workspace_id=?"
    if filename:
        sql += " AND filename=?"
        params.append(filename)
    rows = conn.execute(sql, params).fetchall()
    toks = query_tokens(query)
    scored = []
    for row in rows:
        lower = row["content"].lower()
        score = sum(lower.count(t) for t in toks)
        if score:
            scored.append((score, row))
    scored.sort(key=lambda x: (-x[0], x[1]["filename"], x[1]["chunk_index"]))
    return [(float(-score), row) for score, row in scored[:top_k]]


def search_workspace(workspace_id: str, query: str, filename: str = "", top_k: int = 6) -> dict:
    ws = safe_workspace(workspace_id)
    filename = safe_display_name(filename) if filename else ""
    top_k = max(1, min(int(top_k), 20))
    conn = connect_db()
    pairs = []
    toks = query_tokens(query)
    if toks and has_fts(conn, "chunks_fts"):
        expr = " OR ".join(f'"{t}"' for t in toks)
        try:
            params = [expr, ws]
            sql = """
                SELECT c.id,c.filename,c.chunk_index,c.content,c.locator,bm25(chunks_fts) AS score
                FROM chunks_fts
                JOIN chunks c ON c.id=CAST(chunks_fts.chunk_id AS INTEGER)
                WHERE chunks_fts MATCH ? AND chunks_fts.workspace_id=?
            """
            if filename:
                sql += " AND chunks_fts.filename=?"
                params.append(filename)
            sql += " ORDER BY score LIMIT ?"
            params.append(top_k)
            rows = conn.execute(sql, params).fetchall()
            pairs = [(float(r["score"]), r) for r in rows]
        except sqlite3.OperationalError:
            pairs = []
    if not pairs:
        pairs = fallback_search(conn, ws, query, filename or None, top_k)

    results = [
        {
            "filename": r["filename"],
            "chunk_index": r["chunk_index"],
            "locator": r["locator"],
            "content": r["content"],
            "retrieval_score": score,
        }
        for score, r in pairs
    ]
    full_chars = conn.execute("SELECT COALESCE(SUM(char_count),0) n FROM files WHERE workspace_id=?", (ws,)).fetchone()["n"]
    retrieved_chars = sum(len(r["content"]) for r in results)
    full_tokens = round(full_chars / 4)
    retrieved_tokens = round(retrieved_chars / 4)
    reduction = round((1 - retrieved_chars / full_chars) * 100, 1) if full_chars else 0
    return {
        "ok": True,
        "workspace_id": ws,
        "query": query,
        "filename_filter": filename or None,
        "results": results,
        "metrics": {
            "estimated_full_workspace_tokens": full_tokens,
            "estimated_retrieved_context_tokens": retrieved_tokens,
            "estimated_context_reduction_percent": reduction,
            "note": "Demo estimate uses characters/4; provider tokenization varies.",
        },
    }


def list_files(workspace_id: str) -> dict:
    ws = safe_workspace(workspace_id)
    conn = connect_db()
    rows = conn.execute(
        """
        SELECT f.filename,f.extension,f.created_at AS updated_at,f.char_count,f.chunk_count
        FROM files f
        JOIN (SELECT filename,MAX(id) max_id FROM files WHERE workspace_id=? GROUP BY filename) latest
          ON latest.max_id=f.id
        WHERE f.workspace_id=? ORDER BY f.filename
        """,
        (ws, ws),
    ).fetchall()
    versions = conn.execute(
        "SELECT source_filename,version_filename,created_at FROM versions WHERE workspace_id=? ORDER BY created_at DESC",
        (ws,),
    ).fetchall()
    return {"ok": True, "workspace_id": ws, "files": [dict(r) for r in rows], "versions": [dict(r) for r in versions]}


def save_note(workspace_id: str, title: str, content: str) -> dict:
    ws = safe_workspace(workspace_id)
    title, content = (title or "").strip()[:220], (content or "").strip()
    if not title or not content:
        raise ValueError("title and content are required")
    conn = connect_db()
    cur = conn.execute("INSERT INTO notes(workspace_id,title,content,created_at) VALUES (?,?,?,?)", (ws, title, content, now_iso()))
    if has_fts(conn, "notes_fts"):
        conn.execute("INSERT INTO notes_fts(title,content,workspace_id,note_id) VALUES (?,?,?,?)", (title, content, ws, str(cur.lastrowid)))
    conn.commit()
    return {"ok": True, "workspace_id": ws, "note_id": cur.lastrowid, "message": "Durable workspace memory saved."}


def search_notes(workspace_id: str, query: str, top_k: int = 5) -> dict:
    ws = safe_workspace(workspace_id)
    conn = connect_db()
    toks = query_tokens(query)
    top_k = max(1, min(int(top_k), 10))
    rows = []
    if toks and has_fts(conn, "notes_fts"):
        expr = " OR ".join(f'"{t}"' for t in toks)
        try:
            rows = conn.execute(
                """
                SELECT n.id,n.title,n.content,n.created_at,bm25(notes_fts) score
                FROM notes_fts JOIN notes n ON n.id=CAST(notes_fts.note_id AS INTEGER)
                WHERE notes_fts MATCH ? AND notes_fts.workspace_id=? ORDER BY score LIMIT ?
                """,
                (expr, ws, top_k),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []
    if not rows:
        all_rows = conn.execute("SELECT id,title,content,created_at FROM notes WHERE workspace_id=?", (ws,)).fetchall()
        scored = []
        for row in all_rows:
            txt = (row["title"] + " " + row["content"]).lower()
            score = sum(txt.count(t) for t in toks)
            if score:
                scored.append((score, row))
        scored.sort(key=lambda x: -x[0])
        rows = [r for _, r in scored[:top_k]]
    return {"ok": True, "workspace_id": ws, "results": [dict(r) for r in rows]}


def latest_file_path(conn, ws: str, filename: str) -> Optional[Path]:
    v = conn.execute(
        "SELECT version_path FROM versions WHERE workspace_id=? AND version_filename=? ORDER BY id DESC LIMIT 1",
        (ws, filename),
    ).fetchone()
    if v:
        return Path(v["version_path"])
    row = conn.execute(
        "SELECT original_path FROM files WHERE workspace_id=? AND filename=? ORDER BY id DESC LIMIT 1",
        (ws, filename),
    ).fetchone()
    return Path(row["original_path"]) if row else None


def next_version_name(conn, ws: str, source_filename: str) -> str:
    p = Path(source_filename)
    used = {r["version_filename"] for r in conn.execute("SELECT version_filename FROM versions WHERE workspace_id=?", (ws,)).fetchall()}
    i = 2
    while f"{p.stem}_v{i}{p.suffix}" in used:
        i += 1
    return f"{p.stem}_v{i}{p.suffix}"


def edit_xlsx(source: Path, target: Path, changes: list) -> list:
    shutil.copy2(source, target)
    wb = load_workbook(str(target), data_only=False)
    applied = []
    for ch in changes:
        sheet, cell = ch.get("sheet"), ch.get("cell")
        if not sheet or not cell or "new" not in ch:
            raise ValueError("XLSX change requires sheet, cell and new")
        if sheet not in wb.sheetnames:
            raise ValueError(f"Sheet not found: {sheet}")
        c = wb[sheet][cell]
        old = c.value
        if ch.get("expected") is not None and str(old) != str(ch["expected"]):
            raise ValueError(f"Patch aborted: {sheet}!{cell} expected {ch['expected']!r} but found {old!r}")
        c.value = ch["new"]
        applied.append({"sheet": sheet, "cell": cell, "old": old, "new": ch["new"]})
    wb.save(str(target))
    wb.close()
    check = load_workbook(str(target), data_only=False, read_only=True)
    check.close()
    return applied


def iter_docx_paragraphs(doc):
    for p in doc.paragraphs:
        yield p
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from cell.paragraphs


def replace_in_paragraph(paragraph, find: str, replace: str) -> int:
    full = "".join(run.text for run in paragraph.runs)
    if find not in full:
        return 0
    count = full.count(find)
    new_text = full.replace(find, replace)
    if paragraph.runs:
        paragraph.runs[0].text = new_text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.text = new_text
    return count


def edit_docx(source: Path, target: Path, changes: list) -> list:
    shutil.copy2(source, target)
    doc = Document(str(target))
    applied = []
    for ch in changes:
        find, replace = str(ch.get("find") or ""), str(ch.get("replace") or "")
        if not find:
            raise ValueError("DOCX change requires exact find text")
        count = sum(replace_in_paragraph(p, find, replace) for p in iter_docx_paragraphs(doc))
        if count == 0:
            raise ValueError(f"Patch aborted: exact text not found: {find[:120]}")
        applied.append({"find": find, "replace": replace, "occurrences": count})
    doc.save(str(target))
    Document(str(target))  # parse again as validation
    return applied


def safe_edit(workspace_id: str, patch: dict, public_base_url: str = "") -> dict:
    ws = safe_workspace(workspace_id)
    filename = safe_display_name(patch.get("file"))
    changes = patch.get("changes") or []
    if not changes:
        raise ValueError("patch.changes must not be empty")
    ext = Path(filename).suffix.lower()
    if ext in {".xlsm", ".xlsb"}:
        raise ValueError("Macro-enabled/binary Excel is read-only in this demo to avoid macro corruption.")
    if ext not in {".xlsx", ".docx"}:
        raise ValueError("Safe editing supports XLSX and DOCX only. PDF and other formats are read-only.")
    conn = connect_db()
    source = latest_file_path(conn, ws, filename)
    if not source or not source.exists():
        raise FileNotFoundError(f"File not found in workspace: {filename}")
    version_filename = next_version_name(conn, ws, filename)
    target = workspace_dir(ws) / version_filename
    applied = edit_xlsx(source, target, changes) if ext == ".xlsx" else edit_docx(source, target, changes)
    conn.execute(
        "INSERT INTO versions(workspace_id,source_filename,version_filename,version_path,patch_json,created_at) VALUES (?,?,?,?,?,?)",
        (ws, filename, version_filename, str(target), __import__("json").dumps(patch, ensure_ascii=False), now_iso()),
    )
    conn.commit()
    relative = f"/download/{ws}/{version_filename}"
    return {
        "ok": True,
        "workspace_id": ws,
        "source_file": filename,
        "version_file": version_filename,
        "changes_applied": applied,
        "download_path": relative,
        "download_url": public_base_url.rstrip("/") + relative if public_base_url else relative,
        "safety": "Original left untouched; version saved separately and reopened for validation.",
    }


def resolve_file(workspace_id: str, filename: str) -> Path:
    ws = safe_workspace(workspace_id)
    filename = safe_display_name(filename)
    conn = connect_db()
    path = latest_file_path(conn, ws, filename)
    if not path or not path.exists():
        raise FileNotFoundError(filename)
    return path
