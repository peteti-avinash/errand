import { Brain, Check, CircleSlash, Clock, GraduationCap, Pencil, Route, Plus, Trash2, TriangleAlert, X } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { api, type State } from './api'
import { groups, Sure } from './bits'

export type Fail = (e: unknown) => void
const day = (t: number) => new Date(t * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
const clock = (t: number) => new Date(t * 1000).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
const Empty = ({ title, children }: { title: string; children: ReactNode }) => <div className="empty"><b>{title}</b><p>{children}</p></div>

type Row = { id: number; text: string; created: number; site?: string; about?: string; used?: number }
/** One line that can be changed or deleted. */
function Note({ r, path, icon, edit, load, fail, children }: { r: Row; path: string; icon: ReactNode; edit: boolean; load: () => void; fail: Fail; children?: ReactNode }) {
  const [draft, setDraft] = useState<string | null>(null)
  if (draft !== null) return <li><form className="add" onSubmit={e => { e.preventDefault(); api(`/${path}/${r.id}`, 'PUT', { text: draft }).then(() => { setDraft(null); load() }).catch(fail) }}>
    <input autoFocus value={draft} aria-label="Change the text" onChange={e => setDraft(e.target.value)} onKeyDown={e => { if (e.key === 'Escape') setDraft(null) }} /><button className="btn main" disabled={!draft.trim()}>Save</button><button type="button" className="btn quiet" onClick={() => setDraft(null)}>Cancel</button></form></li>
  return <li>{icon}<span>{r.text}{children}</span><small>{day(r.created)}</small>{edit && <button className="icon" aria-label={`Change: ${r.text}`} title="Change" onClick={() => setDraft(r.text)}><Pencil size={15} /></button>}
    <Sure label={`Forget: ${r.text}`} onYes={() => api(`/${path}/${r.id}`, 'DELETE').then(load).catch(fail)}><Trash2 size={15} /></Sure></li>
}

export function Memory({ st, fail }: { st: State; fail: Fail }) {
  const [rows, setRows] = useState<Row[] | null>(null), [learned, setLearned] = useState<Row[]>([]), [ways, setWays] = useState<{ id: number; task: string; site: string; used: number; created: number }[]>([]), [text, setText] = useState('')
  const load = () => { api('/memories').then(setRows).catch(fail); if (st.lessons) api('/lessons').then(setLearned).catch(fail); api('/ways').then(setWays).catch(() => {}) }
  useEffect(() => { load() }, [])
  return (
    <div className="page"><h1>Memory</h1><p className="lead">What I know about you. It is stored only on this computer, and by default only a local model may read it.</p>
      <label className="tick"><input type="checkbox" checked={st.settings.notice ?? true} onChange={e => api('/settings', 'PUT', { notice: e.target.checked }).catch(fail)} /><span>Fill this by myself<small>From what you write about yourself, and what you look for. Never from a website.</small></span></label>
      <form className="add" onSubmit={e => { e.preventDefault(); api('/memories', 'POST', { text }).then(() => { setText(''); load() }).catch(fail) }}>
        <input value={text} onChange={e => setText(e.target.value)} placeholder="For example: I am vegetarian" aria-label="New fact" /><button className="btn main" disabled={!text.trim()}><Plus size={16} />Add</button></form>
      {!!rows?.length && <ul className="notes">{rows.map(r => <Note key={r.id} r={r} path="memories" icon={<Brain size={16} />} edit={!!st.lessons} load={load} fail={fail} />)}</ul>}
      {rows?.length === 0 && <Empty title="Nothing here yet">Tell me something about you in a chat, or add it above. I will use it when it helps.</Empty>}
      {st.lessons && <><h2>Lessons</h2><p className="lead">What you told me after a task went badly. Press the thumbs-down under an answer to add one. The model that does the task reads these, also a cloud one.</p>
        {learned.length > 0 ? <ul className="notes">{learned.map(r => <Note key={r.id} r={r} path="lessons" icon={<GraduationCap size={16} />} edit load={load} fail={fail}>
          <small className="where">{r.about ? `For tasks like “${r.about.length > 60 ? r.about.slice(0, 60) + '…' : r.about}”${r.site ? ` and on ${r.site}` : ''}` : 'For every task'}{r.used ? ` · used ${r.used === 1 ? 'once' : `${r.used} times`}` : ''}</small></Note>)}</ul> : <p className="hint">No lessons yet.</p>}</>}
      {ways.length > 0 && <><h2>Pages I found the answer on</h2><p className="lead">When a question took a long search, I open the page that had the answer first the next time. Only the address is kept.</p>
        <ul className="notes">{ways.map(w => <Note key={w.id} r={{ id: w.id, text: w.task, created: w.created }} path="ways" icon={<Route size={16} />} edit={false} load={load} fail={fail}><small className="where">{w.site}{w.used ? ` · used ${w.used === 1 ? 'once' : `${w.used} times`}` : ''}</small></Note>)}</ul></>}
    </div>)
}

const SAY: Record<string, [string, typeof Check]> = { done: ['Done', Check], failed: ['Failed', X], stopped: ['Stopped', CircleSlash], unfinished: ['Not finished', TriangleAlert], interrupted: ['Interrupted', CircleSlash],
  running: ['Working', Clock], waiting: ['Waiting for you', Clock], question: ['Has a question', Clock], yours: ['You are driving', Clock] }
export function Activity({ openChat }: { openChat: (id: number) => void }) {
  const [rows, setRows] = useState<any[] | null>(null)
  useEffect(() => { api('/runs').then(setRows).catch(() => {}) }, [])
  return (
    <div className="page"><h1>Activity</h1><p className="lead">Every browser task, kept on this computer for 30 days.</p>
      {rows && groups(rows, r => r.started).map(([d, list]) => <section className="plainsec" key={d}><h2>{d}</h2>
        <ul className="card rows">{list.map(r => { const [label, Icon] = SAY[r.status] ?? [r.status, Clock]; return (
          <li key={r.id}><button className="plain" disabled={!r.chat_id} onClick={() => openChat(r.chat_id)}><i className={'badge ' + r.status}><Icon size={15} strokeWidth={2.4} /></i>
            <span><b>{r.task}</b><small>{[label, clock(r.started), r.ended ? `${Math.max(1, Math.round(r.ended - r.started))} s` : '', r.model.split('/').slice(1).join('/')].filter(Boolean).join(' · ')}</small></span></button></li>) })}</ul></section>)}
      {rows?.length === 0 && <Empty title="No trips yet">When I work on a website for you, it shows up here with every step I took.</Empty>}
    </div>)
}
