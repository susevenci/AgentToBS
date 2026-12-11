import { useState } from 'react'
import Chat from './pages/Chat'
import Sessions from './pages/Sessions'
import Settings from './pages/Settings'
import { loadLLM } from './store'
import type { LLMConfig } from './types'

type Page = 'chat' | 'settings' | 'sessions'

const NAV: { id: Page; label: string; hint: string }[] = [
  { id: 'chat', label: '控制台', hint: '对话与工具' },
  { id: 'sessions', label: '会话档案', hint: '记录与记忆' },
  { id: 'settings', label: '系统配置', hint: '模型与能力' },
]

export default function App() {
  const [page, setPage] = useState<Page>('chat')
  const [llm, setLlm] = useState<LLMConfig>(() => loadLLM())

  return (
    <div className="app-shell">
      <aside className="rail">
        <div className="brand">
          <span className="brand-mark">A/B</span>
          <span className="brand-text">AGENT<span>TOBS</span></span>
        </div>
        <div className="rail-label">导航 / NAVIGATION</div>
        <nav className="nav">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${page === item.id ? 'active' : ''}`}
              onClick={() => setPage(item.id)}
            >
              <span className="nav-index">{item.id === 'chat' ? '01' : item.id === 'sessions' ? '02' : '03'}</span>
              <span className="nav-copy">
                <strong>{item.label}</strong>
                <small>{item.hint}</small>
              </span>
            </button>
          ))}
        </nav>
        <div className="rail-status">
          <span className={`status-dot ${llm.model ? 'on' : ''}`} />
          <div>
            <small>MODEL LINK</small>
            <strong>{llm.model || '未配置'}</strong>
          </div>
        </div>
        <div className="rail-foot">BUILD 1.0 · LOCAL</div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="topbar-title">
            <span className="slash">//</span>
            <span>{NAV.find((item) => item.id === page)?.label}</span>
          </div>
          <div className="topbar-meta">
            <span className="light-source" title="光源：左上" />
            <span>workspace: ./AgentToBS</span>
            <span className="divider" />
            <span>stream: SSE</span>
          </div>
        </header>
        <main className="content">
          {page === 'chat' && <Chat llm={llm} />}
          {page === 'sessions' && <Sessions />}
          {page === 'settings' && (
            <Settings
              initial={llm}
              onSaved={(config) => setLlm(config)}
            />
          )}
        </main>
      </section>
    </div>
  )
}
