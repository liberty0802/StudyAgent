# 📚 StudyAgent — 个人知识库与智能学习助手

一个从 0 到 1 搭建的全栈 AI 智能体项目：上传课程资料 / 技术文档到本地知识库，基于 **RAG（检索增强生成）** 进行**流式多轮对话**，并在回答中标注引用来源。结构清晰、轻量、可直接运行，适合作为技术面试作品集。

## ✨ 功能特性

- **文档管理**：支持上传 `.pdf` / `.md` / `.txt`，自动解析文本 → 切片 → 入库；可查看文档列表与切片数、删除指定文档。
- **RAG 检索**：基于本地向量库 ChromaDB 检索与问题最相关的 Top-3 片段，按相似度阈值过滤。
- **SSE 流式对话**：先推送检索来源，再逐 token 推送回答，最后发送结束标记，前端打字机渲染。
- **多轮上下文**：滑动窗口管理最近 6 轮历史对话，控制 token 消耗。
- **引用标注**：回答末尾标注来源，消息气泡下方可折叠查看参考片段。
- **Agent 工具调用（Function Calling）**：AI 可自主调用工具（`create_todo` 记录待办 / `list_todos` 查询待办），前端可视化展示工具执行链路。
- **学习待办（DDL）面板**：SQLite 持久化待办事项，支持一键勾选完成。
- **Markdown 渲染**：回答支持代码块、列表、表格等富文本排版。

## 🏗️ 架构设计

```
┌────────────┐   HTTP/SSE    ┌──────────────────────────┐
│  React 前端 │ ─────────────▶ │  FastAPI 后端 (main.py)  │
│  (Vite)    │               │                          │
│  双栏布局    │               │  ┌────────────────────┐  │
│  · Sidebar │               │  │ services/rag_service│  │
│  · ChatArea│               │  │  · pypdf 解析文档    │  │
└────────────┘               │  │  · 切片 500/重叠50   │  │
                             │  │  · ChromaDB 检索    │  │
                             │  └────────────────────┘  │
                             │  ┌────────────────────┐  │
                             │  │ services/llm_service│ │
                             │  │  · AsyncOpenAI 流式 │  │
                             │  │  · Prompt 组装      │  │
                             │  └────────────────────┘  │
                             └──────────┬───────────────┘
                                        │
                          ┌─────────────┴──────────────┐
                          │  ChromaDB（本地持久化向量库） │
                          │  DeepSeek API（deepseek-chat）│
                          └────────────────────────────┘
```

### 数据流（一次对话）

1. 前端 `POST /api/chat/stream`，携带 `message` + 最近 `history`。
2. 后端用当前问题在 ChromaDB 检索 Top-3 片段（余弦相似度，阈值过滤）。
3. 命中片段注入 System Prompt，组装消息调用 DeepSeek 流式接口。
4. 通过 `StreamingResponse`（`text/event-stream`）依次推送 `sources` → `chunk` → `done` 事件。
5. 前端用 `fetch` + `ReadableStream` 手动解析 SSE（`EventSource` 不支持 POST），实现打字机渲染与来源折叠展示。

 <img width="1438" height="726" alt="image" src="https://github.com/user-attachments/assets/6b785591-c452-482a-a004-3636cd4e27c7" />


## 🛠️ 技术栈

| 层 | 技术 |
|----|------|
| 后端 | Python 3.10+ · FastAPI · Uvicorn · Pydantic v2 |
| 大模型 | `openai` 异步客户端（`AsyncOpenAI`）· DeepSeek `deepseek-chat` |
| 向量检索 | ChromaDB（本地持久化，默认 MiniLM Embedding，无需额外向量 Key） |
| 文档解析 | `pypdf`（PDF）+ 原生文本读取（md/txt） |
| 流式输出 | FastAPI `StreamingResponse` + SSE |
| 前端 | React 18 + TypeScript + Vite，原生 CSS 双栏布局 |

## 📂 目录结构

```
StudyAgent/
├── README.md
├── .gitignore
├── backend/
│   ├── main.py                    # FastAPI 入口与路由
│   ├── config.py                  # 环境变量 / 配置单例
│   ├── requirements.txt
│   ├── .env.example
│   ├── models/
│   │   ├── schemas.py             # Pydantic 请求/响应模型
│   │   └── database.py            # SQLite 待办持久化
│   └── services/
│       ├── rag_service.py         # 文档解析、切片、ChromaDB 检索
│       ├── agent_tools.py         # Function Calling 工具定义与执行
│       └── llm_service.py         # AsyncOpenAI 流式调用 + 工具循环
└── frontend/
    ├── package.json
    ├── vite.config.ts             # 含 /api 反向代理
    └── src/
        ├── App.tsx                # 全局状态与双栏布局
        ├── api.ts                 # 上传/列表/删除/SSE 流式解析
        ├── types.ts
        └── components/
            ├── Sidebar.tsx        # 左栏：文档管理
            ├── ChatArea.tsx       # 右栏：对话区
            └── MessageBubble.tsx  # 消息气泡 + 可折叠来源
```

## 🚀 本地启动

### 前置要求

- Python 3.10+（推荐 3.11；3.13 需保证 `onnxruntime>=1.19`，见下方提示）
- Node.js 18+

### 1. 启动后端

```bash
cd backend

# 创建虚拟环境（可选但推荐）
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量：复制示例并填入你的 DeepSeek API Key
cp .env.example .env        # Windows: copy .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY

# 启动（在 backend 目录内运行）
uvicorn main:app --reload --port 8000
```

- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/health

### 2. 启动前端

```bash
cd frontend

npm install
npm run dev
```

打开 http://localhost:5173 。前端已配置 Vite 代理，将 `/api` 请求转发到 `http://localhost:8000`。

### 3. 体验流程

1. 点击左侧「＋ 上传文档」，选择一份 PDF / Markdown / 文本文件。
2. 文档解析并切片后出现在列表中（显示切片数）。
3. 在右侧输入框提问（例如“根据我上传的资料，总结一下 X 的核心概念”）。
4. 观察流式打字机输出，回答下方可展开「参考来源片段」。

## 🔌 API 一览

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/health` | 健康检查 |
| `POST` | `/api/documents/upload` | 上传文档（multipart/form-data，字段名 `file`） |
| `GET` | `/api/documents` | 文档列表及切片数 |
| `DELETE` | `/api/documents/{doc_name}` | 删除指定文档 |
| `POST` | `/api/chat/stream` | SSE 流式对话（`message` + `history`，含工具调用） |
| `GET` | `/api/todos` | 待办列表 |
| `PATCH` | `/api/todos/{id}` | 更新待办状态（`pending` / `done`） |

**SSE 事件格式**：

```
event: sources
data: {"sources":[{"filename":"xx.pdf","chunk_index":0,"content":"...","score":0.82}]}

event: chunk
data: {"content":"..."}

event: done
data: {}
```

## ⚙️ 配置说明（backend/.env）

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DEEPSEEK_API_KEY` | — | 必填，DeepSeek API 密钥 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容接口地址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型名 |
| `CHROMA_DB_PATH` | `./chroma_db` | 向量库持久化目录 |
| `CHUNK_SIZE` | `500` | 切片字符长度 |
| `CHUNK_OVERLAP` | `50` | 切片重叠长度 |
| `TOP_K` | `3` | 检索返回片段数 |
| `SIMILARITY_THRESHOLD` | `0.3` | 相似度阈值（0~1） |
| `HISTORY_TURNS` | `6` | 保留最近对话轮数 |

## 💡 技术亮点（面试可展开点）

1. **RAG 全链路**：解析 → 切片（含重叠避免语义截断）→ 向量化入库 → 余弦相似度检索 → 注入 Prompt → 引用标注。
2. **流式 SSE**：`StreamingResponse` 手动构造 `event:` / `data:` 帧；前端因 `EventSource` 不支持 POST 而用 `fetch + ReadableStream` 手写 SSE 解析器，同时规避了代理缓冲（`X-Accel-Buffering: no`）。
3. **滑动窗口上下文**：只保留最近 N 轮历史，控制 token 与成本，体现上下文管理意识。
4. **异步 I/O**：`AsyncOpenAI` + 异步生成器贯穿检索/调用/推送全链路，无阻塞。
5. **轻量可扩展**：`rag_service` / `llm_service` 解耦，后续可替换向量库（Milvus/FAISS）或模型（OpenAI/本地模型）而不动路由层。
6. **标准 Tool Calling 循环**：流式累积 `tool_calls` delta → 推送 `tool_call`/`tool_result` 事件 → 执行工具 → `tool` 角色消息回传 → 第二阶段流式输出最终回答，体现 Agent 的「思考-执行-回复」闭环。

## 🧭 常见问题

- **Python 3.13 下 chromadb 报错**：ChromaDB 默认 Embedding 依赖 `onnxruntime`，请确认安装了 `onnxruntime>=1.19.0`（`pip install -U onnxruntime`）。若仍失败，建议改用 Python 3.11 虚拟环境。
- **首次上传较慢**：首次调用会联网下载 ChromaDB 默认 Embedding 模型（`all-MiniLM-L6-v2`，约 90MB），之后走本地缓存。
- **回答未引用来源**：说明检索相似度未达阈值（默认 0.3），可调低 `SIMILARITY_THRESHOLD` 或加大切片/更换更相关文档。
- **上传报 400**：确认文件为 `.pdf`/`.md`/`.txt`，且内容可提取到文本（扫描版 PDF 无文本层则无法提取）。

## 📌 后续规划（Phase 2，可选）

- Markdown 渲染（`react-markdown`）、代码高亮
- 多知识库 / 集合隔离、按文档标注
- 聊天记录持久化（SQLite）、对话标题生成
- 权限与鉴权、生产部署（Docker + Nginx）
