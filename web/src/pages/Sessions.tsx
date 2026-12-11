import { useEffect, useState } from 'react'
import {
  clearSession,
  deleteSession,
  getMemory,
  getSession,
  getSessions,
} from '../api/client'
import type { MemoryData, SessionInfo, SessionRecord } from '../types'

export default function Sessions() {
  const [sessions, setSessions] = useState<SessionInfo[]>([])
  const [selected, setSelected] = useState('')
  const [records, setRecords] = useState<SessionRecord[]>([])
  const [memory, setMemory] = useState<MemoryData | null>(null)
  const [error, setError] = useState('')

  async function refresh() {
    try {
      const [list, mem] = await Promise.all([getSessions(), getMemory()])
      setSessions(list)
      setMemory(mem)
      if (list.length && !list.some((item) => item.session_id === selected)) {
        setSelected(list[0].session_id)
        setRecords((await getSession(list[0].session_id)).records)
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught))
    }
  }

  useEffect(() => {
    void refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function openSession(id: string) {
    setSelected(id)
    try {
      setRecords((await getSession(id)).records)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught))
    }
  }

  async function remove(id: string) {
    await deleteSession(id)
    setSelected('')
    setRecords([])
    await refresh()
  }

  async function clear(id: string) {
    await clearSession(id)
    setRecords([])
    await refresh()
  }

  return (
    <div className="archive-grid">
      <section className="panel panel-sessions">
        <div className="panel-head">
          <span className="panel-no">01</span>
          <h2>会话记录 <span className="en">RECORDS</span></h2>
          <button className="btn tiny" onClick={() => void refresh()}>刷新</button>
        </div>
        <div className="session-list">
          {sessions.length === 0 && <p className="empty-line">暂无会话记录</p>}
          {sessions.map((session) => (
            <button
              key={session.session_id}
              className={`session-item ${selected === session.session_id ? 'active' : ''}`}
              onClick={() => void openSession(session.session_id)}
            >
              <span className="session-id">{session.session_id.slice(0, 12)}</span>
              <span className="session-preview">{session.preview || '(无消息)'}</span>
              <small>{session.message_count} 条 · {session.updated_at}</small>
            </button>
          ))}
        </div>
      </section>

      <section className="panel panel-records">
        <div className="panel-head">
          <span className="panel-no">02</span>
          <h2>消息流水 <span className="en">LOG</span></h2>
          <span className="panel-note">{selected.slice(0, 12) || 'UNSELECTED'}</span>
          {selected && (
            <span className="head-actions">
              <button className="btn tiny ghost" onClick={() => void clear(selected)}>清空上下文</button>
              <button className="btn tiny danger" onClick={() => void remove(selected)}>删除会话</button>
            </span>
          )}
        </div>
        <div className="record-list">
          {records.length === 0 && <p className="empty-line">选择一个会话以查看逐条消息</p>}
          {records.map((record, index) => (
            <div className={`record-row ${record.role}`} key={index}>
              <span className="record-ts">{record.ts}</span>
              <span className="record-role">{record.role}{record.name ? ` · ${record.name}` : ''}</span>
              <pre>{typeof record.content === 'string' ? record.content : JSON.stringify(record.content, null, 2)}</pre>
            </div>
          ))}
        </div>
      </section>

      <section className="panel panel-memory">
        <div className="panel-head">
          <span className="panel-no">03</span>
          <h2>长期记忆 <span className="en">MEMORY</span></h2>
          <span className="panel-note">MEMORY.md</span>
        </div>
        <pre className="memory-block">{memory?.long_term || '暂无'}</pre>
      </section>

      <section className="panel panel-user">
        <div className="panel-head">
          <span className="panel-no">04</span>
          <h2>用户档案 <span className="en">PROFILE</span></h2>
          <span className="panel-note">USER.md</span>
        </div>
        <pre className="memory-block">{memory?.user_profile || '暂无'}</pre>
      </section>

      <section className="panel panel-episodes">
        <div className="panel-head">
          <span className="panel-no">05</span>
          <h2>情景记忆 <span className="en">EPISODES</span></h2>
          <span className="panel-note">{memory?.episodes.length ?? 0} EPISODES</span>
        </div>
        <div className="episode-list">
          {memory?.episodes.length === 0 && <p className="empty-line">尚无压缩的情景记忆</p>}
          {memory?.episodes.map((episode, index) => (
            <div className="episode-row" key={index}>
              <span>{episode.ts}</span>
              <strong>{episode.message_count} 条消息</strong>
              <p>{episode.summary}</p>
            </div>
          ))}
        </div>
      </section>
      {error && <div className="error-strip archive-error">! {error}</div>}
    </div>
  )
}
