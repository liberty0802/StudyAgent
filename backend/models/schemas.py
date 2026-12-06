"""Pydantic 请求 / 响应模型。"""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """单条历史对话消息。"""
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    """流式对话请求：当前问题 + 最近若干轮历史。"""
    message: str = Field(..., min_length=1, description="当前用户问题")
    history: List[ChatMessage] = Field(default_factory=list, description="最近若干轮历史对话")


class SourceItem(BaseModel):
    """检索到的参考文档片段。"""
    filename: str
    chunk_index: int
    content: str
    score: float


class DocumentInfo(BaseModel):
    """知识库文档列表项。"""
    name: str
    chunk_count: int
    uploaded_at: Optional[str] = None


class DeleteResponse(BaseModel):
    success: bool
    message: str


class Todo(BaseModel):
    """待办事项。"""
    id: int
    title: str
    deadline: Optional[str] = None
    status: Literal["pending", "done"]
    created_at: str


class TodoUpdate(BaseModel):
    """待办状态更新请求。"""
    status: Literal["pending", "done"]
