import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Bot, Check, ChevronDown, Loader2, User } from 'lucide-react'
import type { DisplayMessage } from '../types'

function toolLabel(tool: string): string {
  if (tool === 'create_todo') return '写入待办清单'
  if (tool === 'list_todos') return '查询待办清单'
  return tool
}

export default function MessageBubble({ message }: { message: DisplayMessage }) {
  const [openTool, setOpenTool] = useState<number | null>(null)
  const [activeSource, setActiveSource] = useState<number | null>(null)
  const isUser = message.role === 'user'

  return (
    <div className={`msg ${isUser ? 'msg-user' : 'msg-assistant'}`}>
      <div className="msg-avatar">
        {isUser ? <User size={16} /> : <Bot size={16} />}
      </div>
      <div className="msg-body">
        {/* Agent 工具调用折叠胶囊 */}
        {!isUser && message.toolCalls && message.toolCalls.length > 0 && (
          <div className="tool-calls">
            {message.toolCalls.map((tc, i) => (
              <div
                key={i}
                className={`tool-call ${tc.status} ${openTool === i ? 'open' : ''}`}
              >
                <div
                  className="tool-call-header"
                  onClick={() => setOpenTool(openTool === i ? null : i)}
                >
                  <div className="tool-call-icon">
                    {tc.status === 'running' ? (
                      <Loader2 size={14} className="spin" />
                    ) : (
                      <Check size={14} strokeWidth={3} />
                    )}
                  </div>
                  <div className="tool-call-info">
                    <div className="tool-call-title">
                      {tc.status === 'running'
                        ? `正在调用 ${toolLabel(tc.tool)}…`
                        : `已完成 · ${toolLabel(tc.tool)}`}
                    </div>
                    {tc.status === 'done' && tc.message && (
                      <div className="tool-call-detail">{tc.message}</div>
                    )}
                  </div>
                  <ChevronDown size={14} className="tool-call-chevron" />
                </div>
                {openTool === i && (
                  <div className="tool-call-args">
                    {JSON.stringify(tc.args, null, 2)}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        <div className="msg-bubble">
          {isUser ? (
            message.content
          ) : (
            <div className="markdown-body">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {message.content}
              </ReactMarkdown>
            </div>
          )}
          {message.streaming && <span className="cursor" />}
        </div>

        {/* 引用来源编号标签 */}
        {!isUser && message.sources && message.sources.length > 0 && (
          <div className="sources">
            <div className="source-tags">
              {message.sources.map((s, i) => (
                <button
                  key={i}
                  className={`source-tag ${activeSource === i ? 'active' : ''}`}
                  onClick={() => setActiveSource(activeSource === i ? null : i)}
                >
                  <span className="source-tag-index">{i + 1}</span>
                  {s.filename}
                </button>
              ))}
            </div>
            {activeSource !== null && message.sources[activeSource] && (
              <div className="source-panel">
                <div className="source-item">
                  <div className="source-item-head">
                    [来源: {message.sources[activeSource].filename}] · 相似度{' '}
                    {message.sources[activeSource].score.toFixed(3)}
                  </div>
                  <div className="source-item-content">
                    {message.sources[activeSource].content}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
