"""RAG 服务：文档解析、文本切片、ChromaDB 持久化与检索。"""
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from pypdf import PdfReader

from config import settings


class RAGService:
    COLLECTION_NAME = "studyagent_documents"

    def __init__(self):
        # 本地持久化 ChromaDB（默认路径 backend/chroma_db）
        self._client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
        # 默认本地 Embedding 模型 all-MiniLM-L6-v2，无需额外 API Key
        self._embedding_function = DefaultEmbeddingFunction()
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            embedding_function=self._embedding_function,
            metadata={"hnsw:space": "cosine"},  # 余弦距离，便于直接计算相似度
        )

    # ---------- 文本解析 ----------
    def extract_text(self, filename: str, content: bytes) -> str:
        suffix = Path(filename).suffix.lower()
        if suffix == ".pdf":
            return self._extract_pdf(content)
        if suffix in (".md", ".txt"):
            return content.decode("utf-8", errors="ignore")
        raise ValueError(f"不支持的文件格式: {suffix}")

    @staticmethod
    def _extract_pdf(content: bytes) -> str:
        reader = PdfReader(io.BytesIO(content))
        pages = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                pages.append(text)
        return "\n\n".join(pages)

    # ---------- 文本切片 ----------
    def chunk_text(self, text: str) -> List[str]:
        """按固定长度 + 重叠进行滑动窗口切片。"""
        text = text.strip()
        if not text:
            return []
        size = settings.CHUNK_SIZE
        overlap = settings.CHUNK_OVERLAP
        chunks: List[str] = []
        start = 0
        n = len(text)
        while start < n:
            end = start + size
            chunks.append(text[start:end])
            if end >= n:
                break
            start = end - overlap
        return chunks

    # ---------- 文档管理 ----------
    def add_document(self, filename: str, text: str) -> int:
        chunks = self.chunk_text(text)
        if not chunks:
            return 0
        # 同名文档先删除旧切片，避免重复上传造成数据冗余
        self._collection.delete(where={"source": filename})

        ids = [f"{filename}::{i}" for i in range(len(chunks))]
        now = datetime.now(timezone.utc).isoformat()
        metadatas = [
            {"source": filename, "chunk_index": i, "uploaded_at": now}
            for i in range(len(chunks))
        ]
        self._collection.add(ids=ids, documents=chunks, metadatas=metadatas)
        return len(chunks)

    def list_documents(self) -> List[dict]:
        data = self._collection.get(include=["metadatas"])
        counts: dict = {}
        timestamps: dict = {}
        for meta in data.get("metadatas", []):
            if not meta:
                continue
            source = meta.get("source", "unknown")
            counts[source] = counts.get(source, 0) + 1
            if source not in timestamps:
                timestamps[source] = meta.get("uploaded_at")
        return [
            {"name": name, "chunk_count": cnt, "uploaded_at": timestamps.get(name)}
            for name, cnt in sorted(counts.items())
        ]

    def delete_document(self, doc_name: str) -> bool:
        existing = self._collection.get(where={"source": doc_name}, include=["metadatas"])
        if len(existing.get("ids", [])) == 0:
            return False
        self._collection.delete(where={"source": doc_name})
        return True

    # ---------- 检索 ----------
    def build_retrieval_query(self, message: str, history) -> str:
        """短句追问时，拼接上一轮用户提问，提升多轮对话的上下文召回率。"""
        query = message.strip()
        if not query or len(query) > settings.SHORT_QUERY_THRESHOLD:
            return query
        for m in reversed(history):
            if getattr(m, "role", None) == "user":
                prev = m.content.strip()
                if prev and prev != query:
                    return f"{prev} {query}"
                break
        return query

    def retrieve(self, query: str, top_k: Optional[int] = None) -> List[dict]:
        """检索与 query 最相关的 Top-K 片段，按（已放宽的）相似度阈值过滤。"""
        top_k = top_k or settings.TOP_K
        total = self._collection.count()
        if total == 0:
            return []

        # 检索更多候选（≥ 2×top_k），为「文档多样性」留出空间
        fetch_k = min(max(top_k * 2, 6), total)
        result = self._collection.query(
            query_texts=[query],
            n_results=fetch_k,
            include=["documents", "metadatas", "distances"],
        )

        candidates: List[dict] = []
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        for doc, meta, dist in zip(documents, metadatas, distances):
            # hnsw:space=cosine 下 distance ∈ [0, 2]，相似度 = 1 - distance
            score = 1.0 - dist
            candidates.append(
                {
                    "filename": meta.get("source", "unknown"),
                    "chunk_index": meta.get("chunk_index", 0),
                    "content": doc,
                    "score": round(score, 4),
                }
            )

        # 先按（已放宽的）阈值过滤
        filtered = [c for c in candidates if c["score"] >= settings.SIMILARITY_THRESHOLD]
        # 保底：阈值过滤后为空则返回全部候选，交由大模型自行判断相关性
        if not filtered:
            filtered = candidates

        # 文档多样性：每个文档优先保留一个最高分片段，避免英文向量模型排序偏差
        # 导致单一文档霸榜、其他文档（尤其是刚上传的）漏召回
        diverse: List[dict] = []
        seen_docs: set = set()
        for c in filtered:
            if c["filename"] not in seen_docs:
                seen_docs.add(c["filename"])
                diverse.append(c)
        # 片段数不足 top_k 时，用剩余候选补齐
        for c in filtered:
            if len(diverse) >= top_k:
                break
            if c not in diverse:
                diverse.append(c)
        return diverse[:top_k]


# 模块级单例，供路由直接引用
rag_service = RAGService()
