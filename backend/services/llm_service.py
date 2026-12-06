"""LLM 服务：AsyncOpenAI 流式调用 + Function Calling 工具循环。"""
import json
from typing import AsyncGenerator, Dict, List

from openai import AsyncOpenAI

from config import settings
from models.schemas import ChatMessage
from services.agent_tools import TOOLS, execute_tool

SYSTEM_PROMPT = """你是 StudyAgent，一位基于个人知识库的智能学习助手，具备自主调用工具的能力。

核心铁律（最高优先级，务必严格遵守）：
- 你必须严格且仅依据下方「参考资料」中提供的文档片段作答，严禁基于自身通用常识脑补、推测或补充任何文档中未提及的规则、要求、细节、数字或日期。
- 如果文档片段中没有提到用户询问的内容，必须如实回答「文档中未提及」，绝对不要编造看似合理的信息来填充。

你的职责：
1. 优先逐条依据「参考资料」回答，做到准确、有条理、便于学习。
2. 回答末尾标注引用来源，格式如 [来源: a.txt]。
3. 使用中文回答，语气清晰、友好，适合学习场景。

工具使用原则：
- 当用户要求「记个待办」「提醒我某天交作业」「提取任务并记录」等，调用 create_todo 工具。
- 当用户询问「我有哪些待办」「作业 DDL」等，调用 list_todos 工具。
- 仅在明确需要时调用工具，不要过度调用；普通知识问答无需调用工具。"""


def _build_system_prompt(sources: List[dict], doc_names: List[str]) -> str:
    # 知识库文件清单：让大模型感知知识库中已有哪些文档
    if doc_names:
        knowledge_list = "当前知识库包含以下文档：" + "、".join(doc_names)
    else:
        knowledge_list = "当前知识库为空（尚未上传任何文档）。"

    if not sources:
        return (
            SYSTEM_PROMPT
            + "\n\n# 知识库清单\n"
            + knowledge_list
            + "\n\n当前没有检索到与问题直接相关的参考资料片段，请结合通用知识回答，并说明「知识库中暂无直接相关资料」。"
        )

    blocks = []
    for i, s in enumerate(sources, start=1):
        blocks.append(f"[片段 {i}] 来源: {s['filename']}\n{s['content']}")
    context = "\n\n".join(blocks)
    return (
        SYSTEM_PROMPT
        + "\n\n# 知识库清单\n"
        + knowledge_list
        + "\n\n# 参考资料\n"
        + context
        + "\n\n请优先依据上述参考资料回答，并在回答末尾标注引用来源（如 [来源: a.txt]）。"
    )


class LLMService:
    def __init__(self):
        self._client = AsyncOpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
        )

    def _build_messages(
        self, message: str, history: List[ChatMessage], sources: List[dict], doc_names: List[str]
    ) -> List[dict]:
        messages = [{"role": "system", "content": _build_system_prompt(sources, doc_names)}]
        for m in history:
            messages.append({"role": m.role, "content": m.content})
        messages.append({"role": "user", "content": message})
        return messages

    async def stream_chat(
        self,
        message: str,
        history: List[ChatMessage],
        sources: List[dict],
        doc_names: List[str],
    ) -> AsyncGenerator[Dict, None]:
        """Tool Calling 循环，产出事件 dict：
        {"type": "chunk", "content": ...}
        {"type": "tool_call", "tool": ..., "args": ...}
        {"type": "tool_result", "tool": ..., "success": ..., "message": ...}
        """
        messages = self._build_messages(message, history, sources, doc_names)

        # ---- 第一阶段：带 tools 的流式调用（边推 content，边累积 tool_calls）----
        stream = await self._client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=messages,
            tools=TOOLS,
            stream=True,
            temperature=0.1,
        )
        tool_calls_acc: Dict[int, dict] = {}
        first_content = ""
        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta.content:
                first_content += delta.content
                yield {"type": "chunk", "content": delta.content}
            if delta.tool_calls:
                for tc in delta.tool_calls:
                    acc = tool_calls_acc.setdefault(
                        tc.index, {"id": "", "name": "", "arguments": ""}
                    )
                    if tc.id:
                        acc["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            acc["name"] = tc.function.name
                        if tc.function.arguments:
                            acc["arguments"] += tc.function.arguments

        tool_calls = [
            {
                "id": a["id"],
                "type": "function",
                "function": {"name": a["name"], "arguments": a["arguments"]},
            }
            for a in tool_calls_acc.values()
        ]

        # 未触发工具：content 已流式推送完毕，直接结束
        if not tool_calls:
            return

        # ---- 工具执行循环 ----
        assistant_msg: dict = {"role": "assistant", "tool_calls": tool_calls}
        if first_content:
            assistant_msg["content"] = first_content
        messages.append(assistant_msg)

        for tc in tool_calls:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                args = {}

            yield {"type": "tool_call", "tool": name, "args": args}
            result = execute_tool(name, args)
            yield {
                "type": "tool_result",
                "tool": name,
                "success": result["success"],
                "message": result["message"],
            }
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

        # ---- 第二阶段：流式输出最终自然语言回复（不再携带 tools）----
        stream2 = await self._client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=messages,
            stream=True,
            temperature=0.1,
        )
        async for chunk in stream2:
            if chunk.choices and chunk.choices[0].delta.content:
                yield {"type": "chunk", "content": chunk.choices[0].delta.content}


llm_service = LLMService()
