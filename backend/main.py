"""StudyAgent 后端入口：FastAPI 路由、SSE 流式对话与待办管理。"""
import json
from typing import AsyncGenerator

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from config import settings
from models.database import get_todo, list_todos, update_todo_status
from models.schemas import ChatRequest, DeleteResponse, DocumentInfo, TodoUpdate
from services.llm_service import llm_service
from services.rag_service import rag_service

app = FastAPI(title="StudyAgent API", version="0.2.0")

# 本地开发放开跨域；生产环境请收紧 allow_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_EXTENSIONS = {".pdf", ".md", ".txt"}


def _sse(event: str, data: dict) -> str:
    """构造一条 SSE 事件帧。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/api/health")
async def health():
    return {"status": "ok"}


# ==================== 文档管理 ====================
@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename or "unnamed"
    suffix = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {suffix or '无扩展名'}，仅支持 {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    content = await file.read()
    try:
        text = rag_service.extract_text(filename, content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"文档解析失败: {e}")

    if not text.strip():
        raise HTTPException(status_code=400, detail="未能从文档中提取到有效文本")

    chunk_count = rag_service.add_document(filename, text)
    return {"name": filename, "chunk_count": chunk_count}


@app.get("/api/documents", response_model=list[DocumentInfo])
async def list_documents():
    return rag_service.list_documents()


@app.delete("/api/documents/{doc_name}")
async def delete_document(doc_name: str) -> DeleteResponse:
    ok = rag_service.delete_document(doc_name)
    if not ok:
        raise HTTPException(status_code=404, detail=f"文档不存在: {doc_name}")
    return DeleteResponse(success=True, message=f"已删除文档: {doc_name}")


# ==================== 待办管理 ====================
@app.get("/api/todos")
async def get_todos():
    return list_todos()


@app.patch("/api/todos/{todo_id}")
async def patch_todo(todo_id: int, body: TodoUpdate):
    if get_todo(todo_id) is None:
        raise HTTPException(status_code=404, detail=f"待办不存在: {todo_id}")
    update_todo_status(todo_id, body.status)
    return get_todo(todo_id)


# ==================== 流式对话（RAG + Tool Calling） ====================
@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    # 滑动窗口：只保留最近 N 轮历史
    history = req.history[-settings.HISTORY_TURNS * 2 :]
    # 优化检索 Query：短句追问时拼接上一轮用户提问
    query = rag_service.build_retrieval_query(req.message, history)
    sources = rag_service.retrieve(query)
    # 知识库文件清单（让大模型感知知识库已有文档）
    doc_names = [d["name"] for d in rag_service.list_documents()]

    async def event_generator() -> AsyncGenerator[str, None]:
        # 1. 推送检索到的参考片段
        yield _sse("sources", {"sources": sources})
        try:
            # 2. 工具循环 + 流式回答（chunk / tool_call / tool_result）
            async for event in llm_service.stream_chat(req.message, history, sources, doc_names):
                etype = event["type"]
                if etype == "chunk":
                    yield _sse("chunk", {"content": event["content"]})
                elif etype == "tool_call":
                    yield _sse("tool_call", {"tool": event["tool"], "args": event["args"]})
                elif etype == "tool_result":
                    yield _sse(
                        "tool_result",
                        {
                            "tool": event["tool"],
                            "success": event["success"],
                            "message": event["message"],
                        },
                    )
        except Exception as e:
            yield _sse("error", {"message": str(e)})
        finally:
            # 3. 结束标记（保证始终发送）
            yield _sse("done", {})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用反向代理缓冲，保证逐 token 推送
        },
    )
