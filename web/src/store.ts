import type { LLMConfig, RuntimeConfig } from './types'

const LLM_KEY = 'agenttosbs:llm'
const RUNTIME_KEY = 'agenttosbs:runtime'

const defaultLLM: LLMConfig = {
  base_url: '',
  api_key: '',
  model: '',
  temperature: 0.7,
}

const defaultRuntime: RuntimeConfig = {
  skill_dirs: ['skills'],
  mcp_server_ids: [],
}

export function loadLLM(): LLMConfig {
  try {
    const raw = localStorage.getItem(LLM_KEY)
    if (!raw) return { ...defaultLLM }
    return { ...defaultLLM, ...(JSON.parse(raw) as Partial<LLMConfig>) }
  } catch {
    return { ...defaultLLM }
  }
}

export function saveLLM(config: LLMConfig): void {
  localStorage.setItem(LLM_KEY, JSON.stringify(config))
}

export function loadRuntime(): RuntimeConfig {
  try {
    const raw = localStorage.getItem(RUNTIME_KEY)
    if (!raw) return { ...defaultRuntime }
    return { ...defaultRuntime, ...(JSON.parse(raw) as Partial<RuntimeConfig>) }
  } catch {
    return { ...defaultRuntime }
  }
}

export function saveRuntime(config: RuntimeConfig): void {
  localStorage.setItem(RUNTIME_KEY, JSON.stringify(config))
}

export function makeSessionId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID()
  }
  return `s-${Date.now()}-${Math.random().toString(16).slice(2)}`
}
