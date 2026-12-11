import { useEffect, useState } from 'react'
import Chat from './pages/Chat'
import Sessions from './pages/Sessions'
import Settings from './pages/Settings'
import { loadLLM, loadTheme, saveTheme } from './store'
import type { Theme } from './store'
import type { LLMConfig } from './types'

type Page = 'chat' | 'settings' | 'sessions'

const NAV: { id: Page; label: string; hint: string; sheet: string }[] = [
  { id: 'chat', label: '控制台', hint: 'RUN & TOOLS', sheet: '01' },
  { id: 'sessions', label: '会话档案', hint: 'RECORDS & MEMORY', sheet: '02' },
  { id: 'settings', label: '系统配置', hint: 'MODEL & CAPABILITY', sheet: '03' },
]

export default function App() {
  const [page, setPage] = useState<Page>('chat')
  const [llm, setLlm] = useState<LLMConfig>(() => loadLLM())
  const [theme, setTheme] = useState<Theme>(() => {
    const value = loadTheme()
    document.documentElement.dataset.theme = value
    return value
  })

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    saveTheme(theme)
  }, [theme])

  const current = NAV.find((item) => item.id === page) ?? NAV[0]

  return (
    <div className="app-shell">
      <aside className="rail">
        <div className="brand">
          <span className="brand-mark">A/B</span>
          <span className="brand-text">AGENT<span>TOBS</span></span>
        </div>
        <div className="rail-label">图纸目录 / SHEET INDEX</div>
        <nav className="nav">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${page === item.id ? 'active' : ''}`}
              onClick={() => setPage(item.id)}
              aria-current={page === item.id ? 'page' : undefined}
            >
              <span className="nav-index">{item.sheet}</span>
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
        <div className="rail-foot">REV 1.0 / LOCAL</div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="topbar-title">
            <span className="topbar-brand">AGENTTOBS</span>
            <span className="slash">/</span>
            <span className="topbar-sheet">SHEET {current.sheet}</span>
          </div>
          <div className="topbar-meta">
            <span className="topbar-path">WORKSPACE ./AgentToBS</span>
            <span className="divider" />
            <span className="link-state">
              <span className={`status-dot ${llm.model ? 'on' : ''}`} /> LINK SSE
            </span>
            <button
              className="theme-toggle"
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
              aria-label={`切换到${theme === 'dark' ? '浅色' : '深色'}主题`}
              aria-pressed={theme === 'light'}
              title="切换明暗主题"
            >
              <span className="theme-glyph">{theme === 'dark' ? '◐' : '◑'}</span>
              {theme === 'dark' ? 'DARK' : 'LIGHT'}
            </button>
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
