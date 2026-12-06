import { useEffect, useRef, useState } from 'react'
import { ArrowUp, Sparkles } from 'lucide-react'
import MessageBubble from './MessageBubble'
import type { DisplayMessage } from '../types'

interface Props {
  messages: DisplayMessage[]
  streaming: boolean
  error: string | null
  onSend: (text: string) => Promise<void>
}

const PROMPT_CHIPS = [
  { icon: '📄', text: '总结已上传文档的核心要点' },
  { icon: '📅', text: '帮我记个待办：周五前提交实验报告' },
  { icon: '🔍', text: '查看我当前有哪些未完成的 DDL' },
]

export default function ChatArea({ messages, streaming, error, onSend }: Props) {
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)
  const taRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // 多行自适应高度
  useEffect(() => {
    const ta = taRef.current
    if (ta) {
      ta.style.height = 'auto'
      ta.style.height = Math.min(ta.scrollHeight, 160) + 'px'
    }
  }, [input])

  const submit = async (text?: string) => {
    const value = (text ?? input).trim()
    if (!value || streaming) return
    setInput('')
    await onSend(value)
  }

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  return (
    <main className="chat-area">
      <div className="chat-scroll">
        {messages.length === 0 ? (
          <div className="empty-state">
            <div className="empty-logo">
              <Sparkles size={30} strokeWidth={2} />
            </div>
            <h1 className="empty-title">你的 AI 学习工作台</h1>
            <p className="empty-desc">
              上传课程资料与技术文档到左侧知识库，StudyAgent
              会基于你的资料回答并标注来源；也可以让 AI
              帮你记录学习待办、追踪作业 DDL。
            </p>
            <div className="prompt-chips">
              {PROMPT_CHIPS.map((chip) => (
                <button
                  key={chip.text}
                  className="prompt-chip"
                  onClick={() => submit(chip.text)}
                  disabled={streaming}
                >
                  <span className="prompt-chip-icon">{chip.icon}</span>
                  <span>{chip.text}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m) => <MessageBubble key={m.id} message={m} />)
        )}
        {error && <div className="error-bar">⚠️ {error}</div>}
        <div ref={bottomRef} />
      </div>

      <div className="composer-wrap">
        <div className="composer">
          <textarea
            ref={taRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder={
              streaming ? '正在生成回答…' : '基于知识库提问，或让 AI 帮你记待办…'
            }
            rows={1}
            disabled={streaming}
          />
          <button
            className="send-btn"
            onClick={() => submit()}
            disabled={streaming || !input.trim()}
            title="发送"
          >
            <ArrowUp size={18} strokeWidth={2.4} />
          </button>
        </div>
        <div className="composer-hint">Enter 发送 · Shift + Enter 换行</div>
      </div>
    </main>
  )
}
