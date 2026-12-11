import { useRef, useState } from 'react'
import { cancelChat, streamChat } from '../api/client'
import { loadRuntime, makeSessionId } from '../store'
import type {
  ChatPayload,
  LLMConfig,
  TodoItem,
  ToolEvent,
} from '../types'

interface Message {
  role: 'user' | 'assistant'
  content: string
}

interface SubEvent {
  id: string
  type: string
  status: string
  summary?: string
}

const TODO_ICON: Record<TodoItem['status'], string> = {
  pending: '□',
  in_progress: '▶',
  completed: '✓',
}

export default function Chat({ llm }: { llm: LLMConfig }) {
  const [sessionId, setSessionId] = useState(makeSessionId)
  const [messages, setMessages] = useState<Message[]>([])
  const [toolEvents, setToolEvents] = useState<ToolEvent[]>([])
  const [subEvents, setSubEvents] = useState<SubEvent[]>([])
  const [todos, setTodos] = useState<TodoItem[]>([])
  const [input, setInput] = useState('')
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const abortRef = useRef<AbortController | null>(null)

  function resetSession() {
    setSessionId(makeSessionId())
    setMessages([])
    setToolEvents([])
    setSubEvents([])
    setTodos([])
    setError('')
  }

  async function send() {
    const text = input.trim()
    if (!text || running) return
    if (!llm.base_url || !llm.model) {
      setError('请先在「系统配置」中完成模型连接与选择。')
      return
    }

    const runtime = loadRuntime()
    const payload: ChatPayload = {
      session_id: sessionId,
      message: text,
      llm,
      mcp_server_ids: runtime.mcp_server_ids,
      skill_dirs: runtime.skill_dirs,
    }

    setInput('')
    setError('')
    setToolEvents([])
    setSubEvents([])
    setMessages((prev) => [...prev, { role: 'user', content: text }, { role: 'assistant', content: '' }])
    setRunning(true)

    const controller = new AbortController()
    abortRef.current = controller
    try {
      await streamChat(payload, (event) => {
        const data = event.data
        switch (event.event) {
          case 'token':
            setMessages((prev) => {
              const next = [...prev]
              const last = next[next.length - 1]
              if (last && last.role === 'assistant') {
                next[next.length - 1] = {
                  ...last,
                  content: last.content + String(data.delta ?? ''),
                }
              }
              return next
            })
            break
          case 'tool_call':
            setToolEvents((prev) => [
              ...prev,
              {
                id: String(data.id ?? ''),
                name: String(data.name ?? 'unknown'),
                args: (data.args as Record<string, unknown>) ?? {},
                source: String(data.source ?? 'builtin'),
                agent: String(data.agent ?? 'main'),
                status: 'running',
              },
            ])
            break
          case 'tool_result':
            setToolEvents((prev) =>
              prev.map((item) =>
                item.id === String(data.id)
                  ? {
                      ...item,
                      content: String(data.content ?? ''),
                      elapsed_ms: Number(data.elapsed_ms ?? 0),
                      status: 'done',
                    }
                  : item,
              ),
            )
            break
          case 'todo':
            setTodos((data.todos as TodoItem[]) ?? [])
            break
          case 'subagent':
            setSubEvents((prev) =>
              prev.map((item) =>
                item.id === String(data.id)
                  ? {
                      ...item,
                      status: String(data.status ?? item.status),
                      summary: data.summary ? String(data.summary) : item.summary,
                    }
                  : item,
              ).concat(
                prev.some((item) => item.id === String(data.id))
                  ? []
                  : [
                      {
                        id: String(data.id ?? ''),
                        type: String(data.type ?? 'yingzao'),
                        status: String(data.status ?? 'running'),
                        summary: data.summary ? String(data.summary) : undefined,
                      },
                    ],
              ),
            )
            break
          case 'error':
            setError(String(data.message ?? '未知错误'))
            break
          default:
            break
        }
      }, controller.signal)
    } catch (caught) {
      if (!controller.signal.aborted) {
        setError(caught instanceof Error ? caught.message : String(caught))
      }
    } finally {
      abortRef.current = null
      setRunning(false)
    }
  }

  async function stop() {
    await cancelChat(sessionId)
    abortRef.current?.abort()
    setRunning(false)
  }

  return (
    <div className="chat-grid">
      <section className="panel conversation">
        <div className="panel-head">
          <span className="panel-no">RUN</span>
          <h2>对话主链路 <span className="en">TRANSCRIPT</span></h2>
          <span className="session-tag">
            SESSION {sessionId.slice(0, 8)}
            <button className="icon-btn" onClick={resetSession} title="新建会话">↻</button>
          </span>
        </div>

        <div className="messages">
          {messages.length === 0 && (
            <div className="welcome">
              <div className="welcome-mark">A/B</div>
              <h3>AWAITING INPUT</h3>
              <p>输入任务，观察模型如何拆解计划、调用工具、派遣子智能体并逐步完成。</p>
              <div className="welcome-hints">
                <span>工具 / TOOLS</span><span>MCP</span><span>技能 / SKILLS</span><span>计划 / PLAN</span><span>子智能体 / SUB</span><span>记忆 / MEMORY</span>
              </div>
            </div>
          )}
          {messages.map((message, index) => (
            <article className={`message ${message.role}`} key={index}>
              <div className="message-meta">
                <span className="role-tag">{message.role === 'user' ? 'USER' : 'AGENT'}</span>
                <span className="message-index">#{String(index + 1).padStart(2, '0')}</span>
              </div>
              <div className="message-body">
                {message.content || (running && index === messages.length - 1 ? <span className="caret" /> : '')}
              </div>
            </article>
          ))}
          {error && <div className="error-strip">! {error}</div>}
        </div>

        <div className="composer">
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault()
                void send()
              }
            }}
            placeholder="输入任务… Enter 发送，Shift+Enter 换行"
            rows={3}
          />
          <div className="composer-actions">
            <span className="composer-hint">{running ? 'EXECUTING TOOL CHAIN…' : 'READY // ENTER TO SEND'}</span>
            {running ? (
              <button className="btn danger" onClick={() => void stop()}>停止</button>
            ) : (
              <button className="btn primary" onClick={() => void send()} disabled={!input.trim()}>发送指令 →</button>
            )}
          </div>
        </div>
      </section>

      <aside className="context-column">
        <section className="panel compact">
          <div className="panel-head">
            <span className="panel-no">A</span>
            <h2>执行计划 <span className="en">PLAN</span></h2>
            <span className="panel-note">{todos.filter((item) => item.status === 'completed').length}/{todos.length}</span>
          </div>
          <div className="todo-list">
            {todos.length === 0 && <p className="empty-line">当前无待办事项</p>}
            {todos.map((todo) => (
              <div className={`todo-row ${todo.status}`} key={todo.id}>
                <span className="todo-icon">{TODO_ICON[todo.status]}</span>
                <span>{todo.content}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="panel compact grow">
          <div className="panel-head">
            <span className="panel-no">B</span>
            <h2>工具时间线 <span className="en">TRACE</span></h2>
            <span className="panel-note">{toolEvents.length} CALLS</span>
          </div>
          <div className="tool-list">
            {toolEvents.length === 0 && <p className="empty-line">尚未调用工具</p>}
            {toolEvents.map((tool, index) => (
              <div className={`tool-row ${tool.status}`} key={`${tool.id}-${index}`}>
                <div className="tool-top">
                  <span className="tool-index">{String(index + 1).padStart(2, '0')}</span>
                  <strong>{tool.name}</strong>
                  <span className={`badge ${tool.source}`}>{tool.source}</span>
                </div>
                <div className="tool-args">{JSON.stringify(tool.args ?? {})}</div>
                {tool.status === 'done' && (
                  <div className="tool-result">
                    <span>{tool.elapsed_ms ?? 0}ms</span>
                    <p>{tool.content || '(空结果)'}</p>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>

        <section className="panel compact">
          <div className="panel-head">
            <span className="panel-no">C</span>
            <h2>子智能体 <span className="en">SUB-UNITS</span></h2>
            <span className="panel-note">{subEvents.length} DISPATCHED</span>
          </div>
          <div className="sub-list">
            {subEvents.length === 0 && <p className="empty-line">尚未派遣子智能体</p>}
            {subEvents.map((sub) => (
              <div className="sub-row" key={sub.id}>
                <span className={`status-dot ${sub.status === 'done' ? 'on' : ''}`} />
                <div>
                  <strong>{sub.type}</strong>
                  <small>{sub.status}{sub.summary ? ` · ${sub.summary}` : ''}</small>
                </div>
              </div>
            ))}
          </div>
        </section>
      </aside>
    </div>
  )
}
