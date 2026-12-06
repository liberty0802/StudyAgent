import { useRef, useState } from 'react'
import {
  Calendar,
  CheckCircle2,
  Circle,
  CloudUpload,
  Loader2,
  RefreshCw,
  Sparkles,
  Trash2,
} from 'lucide-react'
import type { DocumentInfo, Todo } from '../types'

interface Props {
  documents: DocumentInfo[]
  todos: Todo[]
  onUpload: (file: File) => Promise<void>
  onDelete: (name: string) => Promise<void>
  onRefresh: () => Promise<void>
  onToggleTodo: (id: number, status: 'pending' | 'done') => Promise<void>
}

function typeOf(name: string): 'pdf' | 'md' | 'txt' {
  const ext = name.split('.').pop()?.toLowerCase()
  if (ext === 'pdf') return 'pdf'
  if (ext === 'md') return 'md'
  return 'txt'
}

function isUrgent(deadline?: string | null): boolean {
  if (!deadline) return false
  const m = deadline.match(/(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return false
  const due = new Date(`${m[1]}-${m[2]}-${m[3]}T00:00:00`).getTime()
  const diff = due - Date.now()
  return diff > 0 && diff < 3 * 24 * 3600 * 1000
}

export default function Sidebar({
  documents,
  todos,
  onUpload,
  onDelete,
  onRefresh,
  onToggleTodo,
}: Props) {
  const fileInput = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [dragOver, setDragOver] = useState(false)

  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return
    setBusy(true)
    try {
      for (const file of Array.from(files)) {
        await onUpload(file)
      }
    } finally {
      setBusy(false)
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  const sortedTodos = [...todos].sort((a, b) => {
    if (a.status !== b.status) return a.status === 'pending' ? -1 : 1
    return b.id - a.id
  })
  const pendingCount = todos.filter((t) => t.status === 'pending').length

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-logo">
          <Sparkles size={19} strokeWidth={2.2} />
        </div>
        <div className="brand-text">
          <div className="brand-title">StudyAgent</div>
          <div className="brand-subtitle">AI Knowledge & Task Workspace</div>
        </div>
        <button className="brand-refresh" onClick={onRefresh} title="刷新">
          <RefreshCw size={14} />
        </button>
      </div>

      <div className="sidebar-scroll">
        <div className="section-label">知识库文档</div>

        <div
          className={`upload-zone ${dragOver ? 'drag-over' : ''}`}
          onClick={() => fileInput.current?.click()}
          onDragOver={(e) => {
            e.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragOver(false)
            handleFiles(e.dataTransfer.files)
          }}
        >
          <div className="upload-icon">
            {busy ? (
              <Loader2 size={18} className="spin" />
            ) : (
              <CloudUpload size={18} />
            )}
          </div>
          <div className="upload-title">{busy ? '上传中…' : '拖拽或点击上传'}</div>
          <div className="upload-hint">支持 PDF · Markdown · TXT</div>
        </div>
        <input
          ref={fileInput}
          type="file"
          accept=".pdf,.md,.txt"
          multiple
          hidden
          onChange={(e) => handleFiles(e.target.files)}
        />

        <ul className="doc-list">
          {documents.length === 0 && (
            <li className="doc-empty">暂无文档，上传资料开始学习</li>
          )}
          {documents.map((doc) => (
            <li key={doc.name} className="doc-item">
              <div className={`doc-type-badge ${typeOf(doc.name)}`}>
                {typeOf(doc.name).toUpperCase()}
              </div>
              <div className="doc-info">
                <span className="doc-name" title={doc.name}>
                  {doc.name}
                </span>
                <span className="doc-count-pill">{doc.chunk_count} 片段</span>
              </div>
              <button
                className="doc-delete"
                onClick={() => onDelete(doc.name)}
                title="删除文档"
              >
                <Trash2 size={14} />
              </button>
            </li>
          ))}
        </ul>

        <div className="section-label">
          学习待办 · DDL
          <span className="section-count">{pendingCount}</span>
        </div>

        <ul className="todo-list">
          {sortedTodos.length === 0 && (
            <li className="todo-empty">暂无待办，对话中说「帮我记个待办」</li>
          )}
          {sortedTodos.map((todo) => (
            <li key={todo.id} className={`todo-item ${todo.status}`}>
              <button
                className="todo-checkbox"
                onClick={() =>
                  onToggleTodo(todo.id, todo.status === 'done' ? 'pending' : 'done')
                }
                title={todo.status === 'done' ? '标记为未完成' : '标记为完成'}
              >
                {todo.status === 'done' ? (
                  <CheckCircle2 size={17} color="var(--success)" />
                ) : (
                  <Circle size={17} />
                )}
              </button>
              <div className="todo-body">
                <span className="todo-title">{todo.title}</span>
                {todo.deadline && (
                  <span
                    className={`todo-deadline ${isUrgent(todo.deadline) ? 'urgent' : ''}`}
                  >
                    <Calendar size={11} />
                    {todo.deadline}
                  </span>
                )}
              </div>
            </li>
          ))}
        </ul>
      </div>

      <div className="sidebar-footer">本地向量检索 · Agent 工具调用 · DeepSeek</div>
    </aside>
  )
}
