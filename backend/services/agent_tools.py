"""Agent 工具定义与执行（Function Calling）。"""
from typing import Any, Dict

from models.database import create_todo, list_todos

# DeepSeek（OpenAI 兼容）的 tools 参数格式
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_todo",
            "description": (
                "创建一条学习待办事项（DDL）。当用户要求记录待办、提醒截止日期、"
                "或从对话/文档中提取任务并记录时调用。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "任务标题/内容，例如：交机器学习实验报告",
                    },
                    "deadline": {
                        "type": "string",
                        "description": "截止时间，例如：2026-12-20 23:59，可为空字符串",
                    },
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_todos",
            "description": "查询当前所有待办事项（或作业 DDL）。当用户询问「我有哪些待办」「作业 DDL」时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def execute_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """执行工具并返回结构化结果（同步，操作极快）。"""
    if name == "create_todo":
        title = str(args.get("title", "")).strip()
        deadline = args.get("deadline") or None
        if not title:
            return {"success": False, "message": "任务标题不能为空"}
        todo = create_todo(title=title, deadline=deadline)
        return {"success": True, "message": f"已写入待办：{todo['title']}", "todo": todo}

    if name == "list_todos":
        todos = list_todos(status="pending")
        if not todos:
            return {"success": True, "message": "当前没有待办事项"}
        return {
            "success": True,
            "message": f"当前共 {len(todos)} 条待办",
            "todos": [
                {"id": t["id"], "title": t["title"], "deadline": t["deadline"]}
                for t in todos
            ],
        }

    return {"success": False, "message": f"未知工具: {name}"}
