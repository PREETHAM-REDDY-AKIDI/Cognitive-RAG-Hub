import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import db
from rag import (
    process_documents,
    get_indexed_files,
    delete_file,
    wipe_database,
    query_rag,
    stream_rag,
    evaluate_answer,
    is_db_empty,
    UPLOAD_DIR,
)


# ── Startup ───────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="RAG API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {"status": "ok", "db_empty": is_db_empty()}


# ── Shared request model ──────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    question:    str
    search_type: str            = "similarity"
    k:           int            = 4
    fetch_k:     int            = 10
    lambda_mult: float          = 0.5
    provider:    str            = "Mistral AI"
    model_name:  str            = "mistral-small-2506"
    history:     list[dict]     = []   # [{role, content}, ...]
    conversation_id: Optional[str] = None


# ── Standard chat (non-streaming) ─────────────────────────────────────────────
@app.post("/api/chat")
def chat(req: ChatRequest):
    if is_db_empty():
        raise HTTPException(400, "No documents indexed. Upload files first.")
    try:
        result = query_rag(
            question=req.question,
            search_type=req.search_type,
            k=req.k,
            fetch_k=req.fetch_k,
            lambda_mult=req.lambda_mult,
            provider=req.provider,
            model_name=req.model_name,
            history=req.history,
        )
        # Persist to DB if conversation_id given
        if req.conversation_id:
            db.add_message(req.conversation_id, "user", req.question)
            db.add_message(req.conversation_id, "ai", result["answer"], sources=result["sources"])
        return result
    except Exception as e:
        raise HTTPException(500, str(e))


# ── Streaming chat ────────────────────────────────────────────────────────────
@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    if is_db_empty():
        raise HTTPException(400, "No documents indexed. Upload files first.")

    # We need to collect the full response after streaming to save it
    async def event_stream():
        full_answer = []
        last_sources = []
        try:
            async for chunk in stream_rag(
                question=req.question,
                search_type=req.search_type,
                k=req.k,
                fetch_k=req.fetch_k,
                lambda_mult=req.lambda_mult,
                provider=req.provider,
                model_name=req.model_name,
                history=req.history,
            ):
                yield chunk
                # Track tokens and sources for DB persistence
                import json as _json
                try:
                    parsed = _json.loads(chunk.removeprefix("data: ").strip())
                    if parsed["type"] == "token":
                        full_answer.append(parsed["value"])
                    elif parsed["type"] == "sources":
                        last_sources = parsed["value"]
                except Exception:
                    pass
        except Exception as e:
            import json as _json
            yield f"data: {_json.dumps({'type': 'error', 'value': str(e)})}\n\n"
            return

        # Persist after full stream
        if req.conversation_id and full_answer:
            db.add_message(req.conversation_id, "user", req.question)
            db.add_message(
                req.conversation_id, "ai",
                "".join(full_answer),
                sources=last_sources
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ── RAGAS Evaluation ──────────────────────────────────────────────────────────
class EvalRequest(BaseModel):
    question:     str
    answer:       str
    contexts:     list[str]
    ground_truth: Optional[str] = None
    message_id:   Optional[str] = None


@app.post("/api/evaluate")
def evaluate(req: EvalRequest):
    try:
        scores = evaluate_answer(
            question=req.question,
            answer=req.answer,
            contexts=req.contexts,
            ground_truth=req.ground_truth,
        )
        return {"scores": scores}
    except Exception as e:
        raise HTTPException(500, str(e))


# ── Document Upload ───────────────────────────────────────────────────────────
@app.post("/api/upload")
async def upload(files: list[UploadFile] = File(...)):
    saved_paths = []
    for file in files:
        dest = os.path.join(UPLOAD_DIR, file.filename)
        with open(dest, "wb") as f:
            f.write(await file.read())
        saved_paths.append(dest)

    count = process_documents(saved_paths)
    if count == 0:
        raise HTTPException(400, "No text could be extracted from the uploaded files.")
    return {"chunks_stored": count, "files": [os.path.basename(p) for p in saved_paths]}


# ── Document Listing / Deletion ───────────────────────────────────────────────
@app.get("/api/documents")
def list_documents():
    return {"documents": get_indexed_files()}


@app.delete("/api/documents/{filename}")
def delete_document(filename: str):
    if not delete_file(filename):
        raise HTTPException(500, f"Failed to delete {filename}")
    return {"deleted": filename}


@app.delete("/api/reset")
def reset_database():
    if not wipe_database():
        raise HTTPException(500, "Failed to wipe the database.")
    return {"status": "reset"}


# ── Conversation History ──────────────────────────────────────────────────────
class NewConversation(BaseModel):
    title:       str
    provider:    str  = "Mistral AI"
    model:       str  = "mistral-small-2506"
    search_type: str  = "similarity"


@app.get("/api/conversations")
def list_convs():
    return {"conversations": db.list_conversations()}


@app.post("/api/conversations")
def create_conv(body: NewConversation):
    conv = db.create_conversation(
        title=body.title,
        provider=body.provider,
        model=body.model,
        search_type=body.search_type,
    )
    return conv


@app.get("/api/conversations/{cid}/messages")
def get_conv_messages(cid: str):
    return {"messages": db.get_messages(cid)}


@app.delete("/api/conversations/{cid}")
def delete_conv(cid: str):
    if not db.delete_conversation(cid):
        raise HTTPException(404, "Conversation not found")
    return {"deleted": cid}
