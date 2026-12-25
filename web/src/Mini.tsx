import { ArrowLeft, Check, Download, MessageSquare, Pencil, Plus, Trash2, WandSparkles, X } from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import { api } from './api'
import { Text } from './ChatView'
import type { Fail } from './Pages'

type Field = { id: string; label: string; kind: 'text' | 'number' | 'choice' | 'check' | 'date'; unit?: string; options?: string[]; min?: number; max?: number }
type Value = string | number | boolean | null | undefined
type Row = { id: number; day: string; data: Record<string, Value> }
export type App = { id: number; title: string; chat: number | null; plan: { title: string; fields: Field[] }; rows: Row[]; n: number; figures: { label: string; text: string; share: number | null }[]; drawn: { how: string; table: string } | null; seen: Record<string, string[]> }

const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }
const short = (day: string) => { const d = new Date(day + 'T12:00'), n = Math.round((new Date(today() + 'T12:00').getTime() - d.getTime()) / 864e5); return n === 0 ? 'Today' : n === 1 ? 'Yesterday' : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', ...(Math.abs(n) > 300 ? { year: 'numeric' } : {}) }) }
const say = (f: Field, v: Value) => v === null || v === undefined || v === '' ? '' : f.kind === 'check' ? (v ? '✓' : '') : f.kind === 'date' ? short(String(v)) : f.kind === 'number' ? (/^[₹$£€]$/.test(f.unit ?? '') ? f.unit + Number(v).toLocaleString() : `${Number(v).toLocaleString()}${f.unit ? (/^[%°]$/.test(f.unit) ? '' : ' ') + f.unit : ''}`) : String(v)

/** One entry: what is asked for each time. The kind of each field decides what it looks like. */
function Entry({ p, row, done, fail }: { p: App; row?: Row; done: () => void; fail: Fail }) {
  const [v, setV] = useState<Record<string, Value>>(row?.data ?? {}), [day, setDay] = useState(row?.day ?? today()), [busy, setBusy] = useState(false), own = useId()
  const put = (k: string, x: Value) => setV(o => ({ ...o, [k]: x })), full = p.plan.fields.some(f => v[f.id] !== undefined && v[f.id] !== null && v[f.id] !== '' && v[f.id] !== false)
  const save = () => { if (!full || busy) return; setBusy(true); api(`/panels/${p.id}`, 'POST', { do: 'write', data: v, day, ...(row ? { row: row.id } : {}) }).then(() => { if (!row) setV({}); done() }).catch(fail).finally(() => setBusy(false)) }
  return <form className="entry" onSubmit={e => { e.preventDefault(); save() }}>
    {p.plan.fields.map(f => { const id = `${own}-${f.id}`, x = v[f.id]
      if (f.kind === 'choice' && f.options!.length < 6) return <fieldset key={f.id}><legend>{f.label}</legend><div className="chips">{f.options!.map(o => <button key={o} type="button" className="chip" aria-pressed={x === o} onClick={() => put(f.id, x === o ? null : o)}>{o}</button>)}</div></fieldset>
      if (f.kind === 'number' && f.max !== undefined && f.max - f.min! < 6) return <fieldset key={f.id}><legend>{f.label}</legend><div className="chips">{Array.from({ length: f.max - f.min! + 1 }, (_, i) => f.min! + i).map(n => <button key={n} type="button" className="chip" aria-pressed={x === n} onClick={() => put(f.id, x === n ? null : n)}>{n}</button>)}</div></fieldset>
      if (f.kind === 'check') return <label key={f.id} className="tick"><input type="checkbox" checked={x === true} onChange={e => put(f.id, e.target.checked)} />{f.label}</label>
      return <label key={f.id} htmlFor={id} className={f.kind}><span>{f.label}{f.unit && <i> {f.unit}</i>}</span>
        {f.kind === 'choice' ? <select id={id} value={String(x ?? '')} onChange={e => put(f.id, e.target.value)}><option value="">–</option>{f.options!.map(o => <option key={o}>{o}</option>)}</select>
          : <input id={id} type={f.kind === 'date' ? 'date' : 'text'} inputMode={f.kind === 'number' ? 'decimal' : undefined} maxLength={300} autoComplete="off" value={String(x ?? '')} list={p.seen[f.id]?.length ? id + '-seen' : undefined} onChange={e => put(f.id, e.target.value)} />}
        {!!p.seen[f.id]?.length && <datalist id={id + '-seen'}>{p.seen[f.id].map(s => <option key={s} value={s} />)}</datalist>}</label> })}
    <footer><input type="date" aria-label="Day" value={day} onChange={e => setDay(e.target.value || today())} /><button className="btn main" disabled={!full || busy}>{busy ? <i className="spin" /> : <Check size={15} />}Save</button></footer>
  </form>
}

function Figures({ p }: { p: App }) {
  return <dl className="figures">{p.figures.map((g, i) => <div key={i}><dt>{g.label}</dt><dd>{g.text}</dd>{g.share !== null && <progress max={1} value={g.share} aria-label={g.label} />}</div>)}</dl>
}
const Drawing = ({ p }: { p: App }) => p.drawn && <div className="drawn"><Text key={p.drawn.table} chart={p.drawn.how}>{p.drawn.table}</Text></div>

/** As a tile: the figures, the last entries, and a form that opens with one press. */
export function Mini({ p, fail, load, open, openChat }: { p: App; fail: Fail; load: () => void; open?: (id: number) => void; openChat?: (id: number) => void }) {
  const [form, setForm] = useState(p.n === 0), first = p.plan.fields[0], check = p.plan.fields.find(f => f.kind === 'check')
  const flip = (r: Row) => api(`/panels/${p.id}`, 'POST', { do: 'write', row: r.id, day: r.day, data: { ...r.data, [check!.id]: !r.data[check!.id] } }).then(load).catch(fail)
  return <>
    {p.n > 0 && <Figures p={p} />}
    <Drawing p={p} />
    {p.rows.length > 0 && <ul className="last">{p.rows.slice(0, 3).map(r => <li key={r.id}>{check ? <label><input type="checkbox" checked={r.data[check.id] === true} aria-label={`${check.label}: ${say(first, r.data[first.id])}`} onChange={() => flip(r)} /></label> : null}
      <b>{say(first, r.data[first.id]) || '–'}</b><span>{p.plan.fields.slice(1).filter(f => f !== check).map(f => say(f, r.data[f.id])).filter(Boolean).slice(0, 3).join(' · ')}</span><time>{short(r.day)}</time></li>)}</ul>}
    {form ? <Entry p={p} fail={fail} done={() => { load(); setForm(false) }} /> : null}
    <footer>{!form ? <button className="btn main" onClick={() => setForm(true)}><Plus size={15} />Add</button> : p.n > 0 && <button className="btn quiet" onClick={() => setForm(false)}><X size={14} />Close</button>}
      {open && p.n > 3 && <button className="btn quiet" onClick={() => open(p.id)}>All {p.n}</button>}{!open && openChat && p.chat && <button className="btn quiet" onClick={() => openChat(p.chat!)}><MessageSquare size={14} />Ask</button>}</footer></>
}

/** The whole page of a small app: every entry, questions about it, and changes in words. */
export function Whole({ id, beat, fail, openChat, back }: { id: number; beat: number; fail: Fail; openChat: (id: number) => void; back: () => void }) {
  const [p, setP] = useState<App | null>(null), [ask, setAsk] = useState(''), [other, setOther] = useState(''), [busy, setBusy] = useState(false), [edit, setEdit] = useState<number | null>(null), [gone, setGone] = useState<Omit<Row, 'id'> | null>(null)
  const load = () => { api<App>(`/panels/${id}?whole=true`).then(setP).catch(fail) }
  useEffect(load, [id, beat])
  if (!p) return <div className="page wide board"><p className="hint" role="status">Loading…</p></div>
  const act = (b: object) => api<Omit<Row, 'id'>>(`/panels/${id}`, 'POST', b)
  const drop = (r: Row) => act({ do: 'drop', row: r.id }).then(x => { setGone(x); setEdit(null); load() }).catch(fail)
  return <div className="page wide board app-page"><button className="btn quiet back" onClick={back}><ArrowLeft size={16} />All panels</button><h1>{p.title}</h1>
    {p.n > 0 && <Figures p={p} />}
    <div className="halves"><section className="card"><h2>New entry</h2><Entry p={p} fail={fail} done={load} /></section>{p.drawn && <section className="card"><Drawing p={p} /></section>}</div>
    {p.n > 0 && <><form className="tryit" onSubmit={e => { e.preventDefault(); if (ask.trim()) act({ do: 'ask', text: ask }).then(r => openChat((r as unknown as { chat: number }).chat)).catch(fail) }}><input value={ask} onChange={e => setAsk(e.target.value)} placeholder="Ask about it, for example: how was this week compared to last week?" aria-label={`Ask about ${p.title}`} /><button className="btn" disabled={!ask.trim()}><MessageSquare size={15} />Ask</button></form>
      <div className="scroll"><table className="rows-of"><thead><tr><th>Day</th>{p.plan.fields.map(f => <th key={f.id} className={f.kind}>{f.label}</th>)}<th><span className="sr">Change</span></th></tr></thead>
        <tbody>{p.rows.map(r => edit === r.id ? <tr key={r.id}><td colSpan={p.plan.fields.length + 2}><Entry p={p} row={r} fail={fail} done={() => { setEdit(null); load() }} /><button className="btn quiet" onClick={() => setEdit(null)}><X size={14} />Close</button></td></tr>
          : <tr key={r.id}><td>{short(r.day)}</td>{p.plan.fields.map(f => <td key={f.id} className={f.kind}>{say(f, r.data[f.id])}</td>)}<td className="do"><button className="icon" aria-label={`Change the entry of ${short(r.day)}`} title="Change" onClick={() => setEdit(r.id)}><Pencil size={14} /></button><button className="icon" aria-label={`Delete the entry of ${short(r.day)}`} title="Delete" onClick={() => drop(r)}><Trash2 size={14} /></button></td></tr>)}</tbody></table></div></>}
    {gone && <p className="hint" role="status">Deleted. <button className="link" onClick={() => act({ do: 'write', ...gone }).then(() => { setGone(null); load() }).catch(fail)}>Undo</button></p>}
    <form className="tryit" onSubmit={e => { e.preventDefault(); if (!other.trim() || busy) return; setBusy(true); act({ do: 'change', text: other }).then(() => { setOther(''); load() }).catch(fail).finally(() => setBusy(false)) }}><input value={other} onChange={e => setOther(e.target.value)} placeholder="Change it: add a notes field, goal 4, rename it to Gym…" aria-label={`Change ${p.title}`} /><button className="btn" disabled={busy || other.trim().length < 3}>{busy ? <i className="spin" /> : <WandSparkles size={15} />}Change</button></form>
    {p.n > 0 && <a className="btn quiet" href={`/api/panels/${id}/csv`} download><Download size={15} />Save as a CSV file</a>}
  </div>
}
