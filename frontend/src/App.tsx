import { useCallback, useEffect, useState } from 'react'
import Sidebar from './components/Sidebar'
import ChatArea from './components/ChatArea'
import {
  deleteDocument,
  listDocuments,
  listTodos,
  streamChat,
  updateTodoStatus,
  uploadDocument,
} from './api'
import type { ChatMessage, DisplayMessage, DocumentInfo, Todo } from './types'
import './App.css'

export default function App() {
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [todos, setTodos] = useState<Todo[]>([])
  const [messages, setMessages] = useState<DisplayMessage[]>([])
  const [streaming, setStreaming] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const refreshDocuments = useCallback(async () => {
    setDocuments(await listDocuments())
  }, [])

  const refreshTodos = useCallback(async () => {
    setTodos(await listTodos())
  }, [])

  useEffect(() => {
    refreshDocuments().catch((e) => setError(String(e)))
    refreshTodos().catch((e) => setError(String(e)))
  }, [refreshDocuments, refreshTodos])

  const handleUpload = useCallback(
    async (file: File) => {
      setError(null)
      await uploadDocument(file)
      await refreshDocuments()
    },
    [refreshDocuments],
  )

  const handleDelete = useCallback(
    async (name: string) => {
      setError(null)
      await deleteDocument(name)
      await refreshDocuments()
    },
    [refreshDocuments],
  )

  const handleToggleTodo = useCallback(
    async (id: number, status: 'pending' | 'done') => {
      await updateTodoStatus(id, status)
      await refreshTodos()
    },
    [refreshTodos],
  )

  const handleSend = useCallback(
    async (text: string) => {
      const userMsg: DisplayMessage = {
        id: crypto.randomUUID(),
        role: 'user',
        content: text,
      }
      const assistantMsg: DisplayMessage = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: '',
        streaming: true,
      }
      // 历史对话取「本轮之前」的消息（不含刚加入的两条）
      const history: ChatMessage[] = messages.map((m) => ({
        role: m.role,
        content: m.content,
      }))

      setMessages((prev) => [...prev, userMsg, assistantMsg])
      setStreaming(true)
      setError(null)

      try {
        await streamChat(text, history, {
          onSources: (sources) =>
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantMsg.id ? { ...m, sources } : m)),
            ),
          onChunk: (chunk) =>
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id ? { ...m, content: m.content + chunk } : m,
              ),
            ),
          onToolCall: (tool, args) =>
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id
                  ? {
                      ...m,
                      toolCalls: [
                        ...(m.toolCalls ?? []),
                        { tool, args, status: 'running' as const },
                      ],
                    }
                  : m,
              ),
            ),
          onToolResult: (tool, _success, message) =>
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id
                  ? {
                      ...m,
                      toolCalls: (m.toolCalls ?? []).map((tc) =>
                        tc.tool === tool && tc.status === 'running'
                          ? { ...tc, status: 'done' as const, message }
                          : tc,
                      ),
                    }
                  : m,
              ),
            ),
          onDone: () => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id ? { ...m, streaming: false } : m,
              ),
            )
            // 工具执行后刷新待办面板
            refreshTodos().catch(() => {})
          },
          onError: (msg) => {
            setError(msg)
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id
                  ? { ...m, streaming: false, content: m.content || '⚠️ 回答出错' }
                  : m,
              ),
            )
          },
        })
      } catch (e) {
        setError(String(e))
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsg.id
              ? { ...m, streaming: false, content: '⚠️ 网络错误，请重试' }
              : m,
          ),
        )
      } finally {
        setStreaming(false)
      }
    },
    [messages, refreshTodos],
  )

  return (
    <div className="app">
      <Sidebar
        documents={documents}
        todos={todos}
        onUpload={handleUpload}
        onDelete={handleDelete}
        onRefresh={refreshDocuments}
        onToggleTodo={handleToggleTodo}
      />
      <ChatArea
        messages={messages}
        streaming={streaming}
        error={error}
        onSend={handleSend}
      />
    </div>
  )
}
