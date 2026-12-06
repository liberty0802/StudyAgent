"""全局配置：从 backend/.env 读取环境变量，提供类型安全的 Settings 单例。"""
import os
from pathlib import Path

from dotenv import load_dotenv

# 加载 backend/.env（若不存在则忽略）
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


class Settings:
    # DeepSeek / OpenAI 兼容配置
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    # ChromaDB 持久化目录
    CHROMA_DB_PATH: str = os.getenv("CHROMA_DB_PATH", str(BASE_DIR / "chroma_db"))

    # 文本切片参数
    CHUNK_SIZE: int = _int("CHUNK_SIZE", 500)
    CHUNK_OVERLAP: int = _int("CHUNK_OVERLAP", 50)

    # 检索参数
    TOP_K: int = _int("TOP_K", 3)
    # 中文短句在默认英文向量模型下相似度偏低，故阈值放宽
    SIMILARITY_THRESHOLD: float = _float("SIMILARITY_THRESHOLD", 0.15)
    # 追问判定阈值：问题长度 ≤ 该值视为短句追问，需拼接上一轮问题
    SHORT_QUERY_THRESHOLD: int = _int("SHORT_QUERY_THRESHOLD", 8)

    # 对话滑动窗口（最近 N 轮，即 2N 条消息）
    HISTORY_TURNS: int = _int("HISTORY_TURNS", 6)


settings = Settings()
