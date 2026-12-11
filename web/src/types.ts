export interface LLMConfig {
  base_url: string
  api_key: string
  model: string
  temperature?: number | null
}

export interface ModelInfo {
  id: string
  owned_by: string | null
}

export interface RuntimeConfig {
  skill_dirs: string[]
  mcp_server_ids: string[]
}

export interface ChatPayload {
  session_id: string
  message: string
  llm: LLMConfig
  mcp_server_ids: string[]
  skill_dirs: string[]
}

export interface ChatEvent {
  event: string
  data: Record<string, unknown>
}

export interface TodoItem {
  id: number
  content: string
  status: 'pending' | 'in_progress' | 'completed'
}

export interface ToolEvent {
  id: string
  name: string
  args?: Record<string, unknown>
  source?: string
  agent?: string
  content?: string
  elapsed_ms?: number
  status: 'running' | 'done'
}

export interface SessionInfo {
  session_id: string
  created_at: string
  updated_at: string
  message_count: number
  preview: string
}

export interface SessionRecord {
  ts: string
  role: string
  content: unknown
  tool_call_id?: string
  tool_calls?: unknown
  name?: string
}

export interface SkillInfo {
  name: string
  description: string
  tags: string[] | string
  path: string
}

export interface MCPServer {
  id: string
  url: string
  enabled: boolean
  timeout_seconds: number
  status?: string
  tools?: { name: string; description: string }[]
}

export interface MemoryData {
  long_term: string
  user_profile: string
  episodes: { ts: string; message_count: number; summary: string }[]
}
