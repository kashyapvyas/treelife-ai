import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from engine import ingest_file, list_files, resolve_file, safe_edit, save_note, search_notes, search_workspace

app = FastAPI(title="Treelife Workspace Service", version="1.0.0")
PUBLIC_BASE_URL = os.getenv("WORKSPACE_PUBLIC_BASE_URL", "")


class SearchRequest(BaseModel):
    workspace_id: str
    query: str
    filename: str = ""
    top_k: int = Field(default=6, ge=1, le=20)


class NoteRequest(BaseModel):
    workspace_id: str
    title: str
    content: str


class NoteSearchRequest(BaseModel):
    workspace_id: str
    query: str
    top_k: int = Field(default=5, ge=1, le=10)


class EditRequest(BaseModel):
    workspace_id: str
    patch: dict


@app.get("/health")
def health():
    return {"ok": True, "service": "treelife-workspace"}


@app.post("/ingest")
async def ingest(workspace_id: str = Form(...), file: UploadFile = File(...)):
    suffix = Path(file.filename or "document").suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        while chunk := await file.read(1024 * 1024):
            tmp.write(chunk)
        tmp_path = Path(tmp.name)
    try:
        return ingest_file(workspace_id, tmp_path, file.filename or "document")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)


@app.get("/files")
def files(workspace_id: str):
    try:
        return list_files(workspace_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/search")
def search(req: SearchRequest):
    try:
        return search_workspace(req.workspace_id, req.query, req.filename, req.top_k)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/notes/save")
def note_save(req: NoteRequest):
    try:
        return save_note(req.workspace_id, req.title, req.content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/notes/search")
def note_search(req: NoteSearchRequest):
    try:
        return search_notes(req.workspace_id, req.query, req.top_k)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/edit")
def edit(req: EditRequest):
    try:
        return safe_edit(req.workspace_id, req.patch, PUBLIC_BASE_URL)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/download/{workspace_id}/{filename}")
def download(workspace_id: str, filename: str):
    try:
        path = resolve_file(workspace_id, filename)
        return FileResponse(str(path), filename=Path(filename).name, media_type="application/octet-stream")
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
