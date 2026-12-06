export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface Source {
  filename: string
  chunk_index: number
  content: string
  score: number
}

export interface DocumentInfo {
  name: string
  chunk_count: number
  uploaded_at?: string
}

export interface Todo {
  id: number
  title: string
  deadline?: string | null
  status: 'pending' | 'done'
  created_at: string
}

export interface ToolCall {
  tool: string
  args: Record<string, any>
  status: 'running' | 'done'
  message?: string
}

export interface DisplayMessage extends ChatMessage {
  id: string
  sources?: Source[]
  toolCalls?: ToolCall[]
  streaming?: boolean
}
