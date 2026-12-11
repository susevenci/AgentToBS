import { useEffect, useState } from 'react'
import {
  getMCPServers,
  getSkills,
  saveMCPServers,
  testLLM,
  testMCPServer,
} from '../api/client'
import { loadRuntime, saveLLM, saveRuntime } from '../store'
import type { LLMConfig, MCPServer, ModelInfo, SkillInfo } from '../types'

interface Props {
  initial: LLMConfig
  onSaved: (config: LLMConfig) => void
}

export default function Settings({ initial, onSaved }: Props) {
  const [baseUrl, setBaseUrl] = useState(initial.base_url)
  const [apiKey, setApiKey] = useState(initial.api_key)
  const [model, setModel] = useState(initial.model)
  const [temperature, setTemperature] = useState(initial.temperature ?? 0.7)
  const [models, setModels] = useState<ModelInfo[]>([])
  const [testing, setTesting] = useState(false)
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null)
  const [skillDirs, setSkillDirs] = useState(loadRuntime().skill_dirs.join(', '))
  const [servers, setServers] = useState<MCPServer[]>([])
  const [skills, setSkills] = useState<SkillInfo[]>([])

  useEffect(() => {
    Promise.allSettled([getMCPServers(), getSkills()]).then(([mcp, list]) => {
      if (mcp.status === 'fulfilled') setServers(mcp.value)
      if (list.status === 'fulfilled') setSkills(list.value.skills)
    })
  }, [])

  async function handleTest() {
    setTesting(true)
    setNotice(null)
    try {
      const result = await testLLM(baseUrl, apiKey)
      setModels(result.models)
      if (!result.ok) {
        setNotice({ ok: false, text: result.error || '连接失败' })
        return
      }
      if (!result.models.some((item) => item.id === model) && result.models.length) {
        setModel(result.models[0].id)
      }
      setNotice({ ok: true, text: `连接成功，发现 ${result.models.length} 个模型` })
    } catch (error) {
      setNotice({ ok: false, text: error instanceof Error ? error.message : String(error) })
    } finally {
      setTesting(false)
    }
  }

  function handleSave() {
    const config: LLMConfig = {
      base_url: baseUrl.trim().replace(/\/$/, ''),
      api_key: apiKey.trim(),
      model,
      temperature,
    }
    saveLLM(config)
    saveRuntime({
      skill_dirs: skillDirs.split(',').map((item) => item.trim()).filter(Boolean),
      mcp_server_ids: servers.filter((server) => server.enabled).map((server) => server.id),
    })
    onSaved(config)
    setNotice({ ok: true, text: '配置已保存到本机浏览器' })
  }

  function updateServer(id: string, patch: Partial<MCPServer>) {
    setServers((prev) => prev.map((server) => (server.id === id ? { ...server, ...patch } : server)))
  }

  async function handleServerTest(id: string) {
    try {
      const result = await testMCPServer(id)
      updateServer(id, {
        status: result.ok ? 'connected' : 'error',
        tools: result.tools,
      })
      setNotice({
        ok: result.ok,
        text: result.ok ? `MCP 已连接，工具 ${result.tools.length} 个` : result.error || 'MCP 连接失败',
      })
    } catch (error) {
      setNotice({ ok: false, text: error instanceof Error ? error.message : String(error) })
    }
  }

  async function handleServerSave() {
    try {
      const saved = await saveMCPServers(servers)
      setServers(saved)
      setNotice({ ok: true, text: 'MCP 配置已保存' })
    } catch (error) {
      setNotice({ ok: false, text: error instanceof Error ? error.message : String(error) })
    }
  }

  return (
    <div className="settings-grid">
      <section className="panel span-two">
        <div className="panel-head">
          <span className="panel-no">01</span>
          <h2>模型连接 <span className="en">MODEL LINK</span></h2>
          <span className="panel-note">OPENAI COMPATIBLE ENDPOINT</span>
        </div>
        <div className="field-grid">
          <label className="field">
            <span>BASE URL</span>
            <input
              value={baseUrl}
              onChange={(event) => setBaseUrl(event.target.value)}
              placeholder="http://127.0.0.1:8000/v1"
              spellCheck={false}
            />
          </label>
          <label className="field">
            <span>API KEY · 仅保存在本机浏览器</span>
            <input
              type="password"
              value={apiKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder="sk-...（本地模型可留空）"
              autoComplete="off"
            />
          </label>
        </div>
        <div className="action-row">
          <button className="btn primary" onClick={handleTest} disabled={testing || !baseUrl.trim()}>
            {testing ? '测试连接中…' : '测试连接 / 拉取模型'}
          </button>
          <button className="btn" onClick={handleSave} disabled={!baseUrl.trim()}>
            保存配置
          </button>
          {notice && <span className={`notice ${notice.ok ? 'good' : 'bad'}`}>{notice.text}</span>}
        </div>

        <div className="model-block">
          <div className="subhead">选择模型 <small>{models.length} AVAILABLE</small></div>
          {models.length === 0 ? (
            <p className="empty-line">测试连接后，可用模型会显示在这里。</p>
          ) : (
            <div className="model-list">
              {models.map((item) => (
                <button
                  key={item.id}
                  className={`model-chip ${model === item.id ? 'selected' : ''}`}
                  onClick={() => setModel(item.id)}
                >
                  <span className="chip-dot" />
                  {item.id}
                  <small>{item.owned_by || 'local'}</small>
                </button>
              ))}
            </div>
          )}
          <label className="field narrow">
            <span>当前模型</span>
            <input value={model} onChange={(event) => setModel(event.target.value)} placeholder="先测试连接或手动输入" />
          </label>
          <label className="field narrow">
            <span>TEMPERATURE · {temperature.toFixed(1)}</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.1}
              value={temperature}
              onChange={(event) => setTemperature(Number(event.target.value))}
            />
          </label>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <span className="panel-no">02</span>
          <h2>技能目录 <span className="en">SKILLS</span></h2>
          <span className="panel-note">SKILL.md SCAN</span>
        </div>
        <label className="field">
          <span>目录路径 · 逗号分隔，相对工作区</span>
          <input value={skillDirs} onChange={(event) => setSkillDirs(event.target.value)} spellCheck={false} />
        </label>
        <div className="mini-list">
          {skills.length === 0 && <p className="empty-line">没有扫描到技能。放入 SKILL.md 后刷新页面。</p>}
          {skills.map((skill) => (
            <div className="mini-item" key={skill.name}>
              <strong>{skill.name}</strong>
              <small>{skill.description || skill.path}</small>
            </div>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <span className="panel-no">03</span>
          <h2>MCP 服务 <span className="en">SERVERS</span></h2>
          <span className="panel-note">STREAMABLE HTTP</span>
        </div>
        <div className="mcp-list">
          {servers.map((server) => (
            <div className="mcp-item" key={server.id}>
              <input
                className="mcp-url"
                value={server.url}
                onChange={(event) => updateServer(server.id, { url: event.target.value })}
                placeholder="http://127.0.0.1:8765/mcp"
                spellCheck={false}
              />
              <div className="mcp-actions">
                <label className="toggle">
                  <input
                    type="checkbox"
                    checked={server.enabled}
                    onChange={(event) => updateServer(server.id, { enabled: event.target.checked })}
                  />
                  启用
                </label>
                <button className="btn tiny" onClick={() => handleServerTest(server.id)}>测试</button>
                <button
                  className="btn tiny ghost"
                  onClick={() => setServers((prev) => prev.filter((item) => item.id !== server.id))}
                >
                  移除
                </button>
              </div>
              <div className="mcp-status">
                <span className={`status-dot ${server.status === 'connected' ? 'on' : ''}`} />
                {server.status || '未测试'}
                {server.tools?.length ? ` · ${server.tools.length} 个工具` : ''}
              </div>
            </div>
          ))}
        </div>
        <div className="action-row">
          <button
            className="btn"
            onClick={() =>
              setServers((prev) => [
                ...prev,
                { id: `srv-${Date.now()}`, url: '', enabled: true, timeout_seconds: 10 },
              ])
            }
          >
            + 添加服务
          </button>
          <button className="btn primary" onClick={handleServerSave}>保存 MCP 配置</button>
        </div>
      </section>
    </div>
  )
}
