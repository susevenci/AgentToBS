import type {
  ChatEvent,
  ChatPayload,
  MCPServer,
  MemoryData,
  ModelInfo,
  SessionInfo,
  SessionRecord,
  SkillInfo,
} from '../types'

async function jsonRequest<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) {
    let detail = `请求失败 (${response.status})`
    try {
      const body = await response.json()
      if (body.detail) detail = String(body.detail)
    } catch {
      /* 响应不是 JSON 时保留默认文案 */
    }
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}

export async function testLLM(base_url: string, api_key: string): Promise<{
  ok: boolean
  models: ModelInfo[]
  error: string | null
}> {
  return jsonRequest('/api/llm/test', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ base_url, api_key }),
  })
}

export async function listModels(base_url: string, api_key: string): Promise<ModelInfo[]> {
  const params = new URLSearchParams({ base_url, api_key })
  return jsonRequest(`/api/llm/models?${params.toString()}`)
}

export async function getSkills(): Promise<{ skills: SkillInfo[]; warnings: string[] }> {
  return jsonRequest('/api/skills')
}

export async function getMCPServers(): Promise<MCPServer[]> {
  return jsonRequest('/api/mcp/servers')
}

export async function saveMCPServers(servers: MCPServer[]): Promise<MCPServer[]> {
  return jsonRequest('/api/mcp/servers', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      servers: servers.map(({ id, url, enabled, timeout_seconds }) => ({
        id,
        url,
        enabled,
        timeout_seconds,
      })),
    }),
  })
}

export async function testMCPServer(id: string): Promise<{
  ok: boolean
  tools: { name: string; description: string }[]
  error: string | null
}> {
  return jsonRequest(`/api/mcp/servers/${encodeURIComponent(id)}/test`, {
    method: 'POST',
  })
}

export async function getSessions(): Promise<SessionInfo[]> {
  return jsonRequest('/api/sessions')
}

export async function getSession(id: string): Promise<{ session_id: string; records: SessionRecord[] }> {
  return jsonRequest(`/api/sessions/${encodeURIComponent(id)}`)
}

export async function deleteSession(id: string): Promise<{ deleted: boolean }> {
  return jsonRequest(`/api/sessions/${encodeURIComponent(id)}`, { method: 'DELETE' })
}

export async function clearSession(id: string): Promise<{ cleared: boolean }> {
  return jsonRequest(`/api/sessions/${encodeURIComponent(id)}/clear`, { method: 'POST' })
}

export async function getMemory(): Promise<MemoryData> {
  return jsonRequest('/api/memory')
}

export async function streamChat(
  payload: ChatPayload,
  onEvent: (event: ChatEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  })
  if (!response.ok || !response.body) {
    throw new Error(`聊天请求失败 (${response.status})`)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    let index = buffer.indexOf('\n\n')
    while (index >= 0) {
      const frame = buffer.slice(0, index)
      buffer = buffer.slice(index + 2)
      const eventLine = frame.split('\n').find((line) => line.startsWith('event: '))
      const dataLine = frame.split('\n').find((line) => line.startsWith('data: '))
      if (eventLine && dataLine) {
        try {
          onEvent({
            event: eventLine.slice(7).trim(),
            data: JSON.parse(dataLine.slice(6)) as Record<string, unknown>,
          })
        } catch {
          /* 忽略无法解析的单帧，不中断流 */
        }
      }
      index = buffer.indexOf('\n\n')
    }
  }
}

export async function cancelChat(sessionId: string): Promise<void> {
  await fetch('/api/chat/cancel', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId }),
  })
}
