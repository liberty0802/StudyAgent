import type { ChatMessage, DocumentInfo, Source, Todo } from './types'

const BASE = '/api'

async function readError(res: Response): Promise<string> {
  try {
    const body = await res.json()
    return body.detail ?? res.statusText
  } catch {
    return res.statusText
  }
}

// ===== 文档 =====
export async function uploadDocument(
  file: File,
): Promise<{ name: string; chunk_count: number }> {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(`${BASE}/documents/upload`, { method: 'POST', body: form })
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}

export async function listDocuments(): Promise<DocumentInfo[]> {
  const res = await fetch(`${BASE}/documents`)
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}

export async function deleteDocument(name: string): Promise<void> {
  const res = await fetch(`${BASE}/documents/${encodeURIComponent(name)}`, {
    method: 'DELETE',
  })
  if (!res.ok) throw new Error(await readError(res))
}

// ===== 待办 =====
export async function listTodos(): Promise<Todo[]> {
  const res = await fetch(`${BASE}/todos`)
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}

export async function updateTodoStatus(
  id: number,
  status: 'pending' | 'done',
): Promise<Todo> {
  const res = await fetch(`${BASE}/todos/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}

// ===== 流式对话 =====
export interface StreamCallbacks {
  onSources: (sources: Source[]) => void
  onChunk: (text: string) => void
  onToolCall: (tool: string, args: Record<string, any>) => void
  onToolResult: (tool: string, success: boolean, message: string) => void
  onDone: () => void
  onError: (message: string) => void
}

/** 通过 fetch + ReadableStream 解析后端 SSE 流（EventSource 不支持 POST，故手动解析）。 */
export async function streamChat(
  message: string,
  history: ChatMessage[],
  cb: StreamCallbacks,
): Promise<void> {
  const res = await fetch(`${BASE}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, history }),
  })
  if (!res.ok || !res.body) {
    throw new Error(await readError(res))
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const frames = buffer.split('\n\n')
    buffer = frames.pop() ?? ''
    for (const frame of frames) {
      const parsed = parseSSE(frame)
      if (!parsed) continue
      let payload: any
      try {
        payload = JSON.parse(parsed.data)
      } catch {
        continue
      }
      switch (parsed.event) {
        case 'sources':
          cb.onSources(payload.sources ?? [])
          break
        case 'chunk':
          cb.onChunk(payload.content ?? '')
          break
        case 'tool_call':
          cb.onToolCall(payload.tool ?? '', payload.args ?? {})
          break
        case 'tool_result':
          cb.onToolResult(payload.tool ?? '', !!payload.success, payload.message ?? '')
          break
        case 'error':
          cb.onError(payload.message ?? '未知错误')
          break
        case 'done':
          cb.onDone()
          break
      }
    }
  }
}

function parseSSE(frame: string): { event: string; data: string } | null {
  let event = 'message'
  let data = ''
  for (const line of frame.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) data += line.slice(5).trim()
  }
  if (!data) return null
  return { event, data }
}
