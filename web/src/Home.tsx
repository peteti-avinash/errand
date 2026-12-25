import { ArrowUpRight, BellRing, Blocks, CalendarClock, Eye, KeyRound, LayoutGrid, ListChecks, Maximize2, MessageSquare, Minus, Plus, RotateCw, Trash2, Undo2, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, type State } from './api'
import { Sure } from './bits'
import { Text } from './ChatView'
import type { Fail } from './Pages'
import { Mini, Whole, type App } from './Mini'
import type { View } from './Rail'

type Later = { id: number; chat: number; next: number; text: string; often: string }
export type Panel = Partial<App> & { id: number; kind: 'ask' | 'list' | 'later' | 'count' | 'app'; title: string; chat: number | null; goal: number; ask?: string; chart?: string | null; text?: string; at?: number; busy?: boolean; often?: string; next?: number | null; trouble?: string; quick?: boolean
  list?: string; items?: { id: number; text: string }[]; later?: Later[]; week?: { day: string; n: number }[]; streak?: number }
type Do = { label: string; feature?: number; view?: View; remind?: { at: number; text: string }; chat?: number | null; say?: string; url?: string; signin?: { account: number; name: string; address: string } }
type Card = { key: string; kind: 'feature' | 'watch' | 'signin' | 'undone' | 'ahead'; title: string; text: string; do: Do[] }
const ICON = { feature: Blocks, watch: Eye, signin: KeyRound, undone: Undo2, ahead: CalendarClock }

const when = (t: number) => {
  const d = new Date(t * 1000), now = new Date(), days = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date(now).setHours(0, 0, 0, 0)) / 864e5), clock = d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })
  return days === 0 ? clock : days === 1 ? `Tomorrow, ${clock}` : days === -1 ? `Yesterday, ${clock}` : days > 1 && days < 7 ? `${d.toLocaleDateString(undefined, { weekday: 'long' })}, ${clock}` : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}

/** A list with boxes to tick. What is ticked stays in sight, crossed out, until the page is opened again. */
function Items({ p, fail }: { p: Panel; fail: Fail }) {
  const [gone, setGone] = useState<string[]>([]), [text, setText] = useState(''), items = p.items ?? []
  const send = (what: string, x: string) => api('/items', 'POST', { list: p.list, do: what, x }).catch(fail)
  const all = [...items.map(i => i.text), ...gone.filter(g => !items.some(i => i.text === g))]
  return <>
    {all.length ? <ul className="tickable">{all.map(t => { const off = !items.some(i => i.text === t); return <li key={t}><label className={off ? 'ticked' : ''}><input type="checkbox" checked={off} onChange={() => { setGone(g => off ? g.filter(x => x !== t) : [...g, t]); send(off ? 'add' : 'drop', t) }} />{t}</label></li> })}</ul> : <p className="hint">Nothing on it.</p>}
    <form className="tryit" onSubmit={e => { e.preventDefault(); if (text.trim()) send('add', text.trim()); setText('') }}><input value={text} onChange={e => setText(e.target.value)} placeholder="Add something" aria-label={`Add to ${p.title}`} /><button className="icon" aria-label="Add" disabled={!text.trim()}><Plus size={17} /></button></form></>
}

function Count({ p, act }: { p: Panel; act: (b: object) => void }) {
  const week = p.week ?? [], today = week[week.length - 1]?.n ?? 0, top = Math.max(p.goal, 1, ...week.map(d => d.n))
  return <>
    <div className="count-now"><button className="btn" aria-label={`One less: ${p.title}`} disabled={!today} onClick={() => act({ do: 'tick', n: -1 })}><Minus size={18} /></button>
      <p role="status"><b>{today}</b>{p.goal ? ` of ${p.goal}` : ''} today</p><button className="btn main" aria-label={`One more: ${p.title}`} onClick={() => act({ do: 'tick', n: 1 })}><Plus size={18} /></button></div>
    <ol className="week" aria-label="The last seven days">{week.map(d => <li key={d.day} title={`${d.n}`}><i className={d.n >= Math.max(1, p.goal) ? 'full' : ''} style={{ height: `${Math.max(4, d.n / top * 100)}%` }} /><span>{new Date(d.day + 'T12:00').toLocaleDateString(undefined, { weekday: 'narrow' })}</span><em className="sr">{d.n}</em></li>)}</ol>
    {(p.streak ?? 0) > 1 && <p className="hint">{p.streak} days in a row</p>}</>
}

export function PanelTile({ p, fail, load, openChat, open }: { p: Panel; fail: Fail; load: () => void; openChat?: (id: number) => void; open?: (id: number) => void }) {
  const act = (b: object) => api(`/panels/${p.id}`, 'POST', b).then(load).catch(fail)
  return <section className={'tile is-' + p.kind} aria-label={p.title}>
    <header><h2>{p.title}</h2>
      {p.kind === 'app' && open && <button className="icon" aria-label={`Open ${p.title}`} title="Open it large" onClick={() => open(p.id)}><Maximize2 size={14} /></button>}
      {p.kind === 'ask' && <button className={'icon' + (p.busy ? ' turning' : '')} disabled={p.busy} aria-label={`Ask again: ${p.title}`} title="Ask again" onClick={() => act({ do: 'refresh' })}><RotateCw size={15} /></button>}
      <Sure label={`Delete the panel ${p.title}`} onYes={() => act({ do: 'delete' })}><Trash2 size={14} /></Sure></header>
    {p.kind === 'list' && <Items p={p} fail={fail} />}
    {p.kind === 'count' && <Count p={p} act={act} />}
    {p.kind === 'app' && <Mini p={p as Panel & App} fail={fail} load={load} open={open} openChat={openChat} />}
    {p.kind === 'later' && (p.later?.length ? <ul className="coming">{p.later.map(l => <li key={l.id}><button onClick={() => openChat?.(l.chat)}><b>{l.text}</b><span>{when(l.next)}{l.often && ` · ${l.often}`}</span></button></li>)}</ul> : <p className="hint">Nothing is planned. Write “remind me at 6 to call mom” in a chat.</p>)}
    {p.kind === 'ask' && <>
      <div className="said" tabIndex={0}>{p.text ? <Text chart={p.chart ?? undefined}>{p.text}</Text> : p.trouble ? <p>{p.trouble}</p> : <p className="hint" role="status">{p.busy ? 'Finding out…' : 'Not asked yet.'}</p>}</div>
      {p.text && p.trouble && <p className="hint">The last try did not work, so this is the answer from before.</p>}
      <footer><span>{p.busy && p.text ? 'Bringing it up to date…' : p.at ? when(p.at) : ''}</span>
        {!p.quick && !!p.at && <select aria-label={`How often: ${p.title}`} value={p.often ? 'own' : ''} onChange={e => act({ do: 'every', often: e.target.value })}>{p.often && <option value="own">{p.often}</option>}<option value="">only when I press</option><option value="morning">every morning at 8</option><option value="hour">every hour</option></select>}
        {openChat && p.chat && <button className="btn quiet" onClick={() => openChat(p.chat!)}><MessageSquare size={14} />Reply</button>}</footer></>}
  </section>
}

/** In the chat, right after it was made: the panel itself, filling up. */
export function PanelIn({ id, fail }: { id: number; fail: Fail }) {
  const [p, setP] = useState<Panel | null>(null), busy = useRef(true)
  const load = () => { api<Panel>(`/panels/${id}`).then(x => { busy.current = !!x.busy; setP(x) }).catch(() => { busy.current = false; setP(null) }) }
  useEffect(() => { load(); const t = setInterval(() => { if (busy.current) load() }, 1500); return () => clearInterval(t) }, [id])
  return p && <div className="tile-in"><PanelTile p={p} fail={fail} load={load} /></div>
}

const TRY = ['The weather in Hyderabad', 'Workout tracker', 'My shopping list', 'My reminders', 'Track glasses of water, 8 a day', 'Study tracker', 'Mood journal', 'Countdown to 1 January', 'Job application tracker', 'Top 5 news every morning']
type Ways = { st: State; fail: Fail; beat: number; openChat: (id: number) => void; go: (v: View, tab?: string) => void; say: (chat: number | null, text: string) => void }

/** The panels and the cards, and what can be done with them. */
function useHome({ st, fail, beat }: { st: State; fail: Fail; beat: number }) {
  const [d, setD] = useState<{ cards: Card[]; panels: Panel[] } | null>(null)
  const load = () => { api<{ cards: Card[]; panels: Panel[] }>('/home').then(setD).catch(fail) }
  useEffect(load, [beat, st.busy.length])
  return { d, load }
}

/** What needs a decision now, each with a button that does it. */
function Acts({ cards, fail, load, openChat, go, say }: { cards: Card[]; load: () => void } & Omit<Ways, 'st' | 'beat'>) {
  const [signing, setSigning] = useState('')
  const away = (k: string) => api('/cards', 'POST', { key: k }).then(load).catch(fail)
  const press = (c: Card, a: Do) => a.feature ? api(`/features/${a.feature}`, 'POST', { do: 'on' }).then(load).catch(fail) : a.signin ? api('/signin', 'POST', { address: a.signin.address, account: a.signin.account }).then(() => setSigning(c.key)).catch(fail)
    : a.remind ? api('/remind', 'POST', a.remind).then(() => away(c.key)).catch(fail) : a.view ? go(a.view) : a.say ? say(a.chat ?? null, a.say) : openChat(a.chat!)
  if (!cards.length) return null
  return <div className="acts">{cards.map(c => { const Icon = ICON[c.kind] ?? BellRing; return <section key={c.key} className="act" aria-label={c.title}>
    <span className="badge"><Icon size={17} /></span><div><h2>{c.title}</h2>{c.text && <p>{c.text}</p>}
      {signing === c.key ? <footer><span role="status">Sign in in the window that opened.</span><button className="btn main" onClick={() => api('/control', 'POST', { to: 'agent' }).then(() => { setSigning(''); away(c.key) }).catch(fail)}>I’m signed in</button></footer>
        : <footer>{c.do.map((a, i) => a.url ? <a key={a.label} className={'btn' + (i ? ' quiet' : ' main')} href={a.url} target="_blank" rel="noreferrer noopener">{a.label}<ArrowUpRight size={14} /></a> : <button key={a.label} className={'btn' + (i ? ' quiet' : ' main')} onClick={() => press(c, a)}>{a.label}</button>)}</footer>}</div>
    <button className="icon" aria-label={`Put away: ${c.title}`} title="Put away" onClick={() => away(c.key)}><X size={15} /></button></section> })}</div>
}

/** One field for a new panel. A plan that a model draws up takes some seconds. */
function NewPanel({ have, fail, load, most, only }: { have: string[]; fail: Fail; load: () => void; most: number; only?: boolean }) {
  const [text, setText] = useState(''), [busy, setBusy] = useState(false)
  const add = (t: string) => { setBusy(true); api('/panels', 'POST', { text: t }).then(() => { setText(''); load() }).catch(fail).finally(() => setBusy(false)) }
  return <>
    <form className="tryit" onSubmit={e => { e.preventDefault(); if (text.trim() && !busy) add(text.trim()) }}><input value={text} onChange={e => setText(e.target.value)} placeholder={only ? 'New panel: what should it do?' : 'Add a panel: what should it show or keep for you?'} aria-label="What should the new panel show?" /><button className="btn main" disabled={busy || text.trim().length < 3} aria-label="Add">{busy ? <i className="spin" /> : <Plus size={16} />}{!only && 'Add'}</button></form>
    {busy && <p className="hint" role="status">Making it…</p>}
    {most > 0 && <div className="chips" role="group" aria-label="Examples">{TRY.filter(t => !have.some(h => t.toLowerCase().includes(h) || h.split(' ')[0].length > 3 && t.toLowerCase().includes(h.split(' ')[0].replace(/s$/, '')))).slice(0, most).map(t => <button key={t} className="chip" disabled={busy} onClick={() => add(t)}>{t}</button>)}</div>}</>
}

/** The panels beside the chat: always in sight while you talk. */
export function Side({ close, ...w }: Ways & { close: () => void }) {
  const { d, load } = useHome(w)
  if (!d) return <aside className="side" aria-label="Panels" />
  return <aside className="side" aria-label="Panels">
    <header><b>Panels</b><button className="icon" aria-label="All panels" title="All panels, large" onClick={() => w.go('board')}><LayoutGrid size={16} /></button><button className="icon" aria-label="Hide the panels" title="Hide the panels" onClick={close}><X size={16} /></button></header>
    <div className="stack"><Acts cards={d.cards.slice(0, 3)} load={load} {...w} />
      {d.panels.map(p => <PanelTile key={p.id} p={p} fail={w.fail} load={load} openChat={w.openChat} open={i => w.go('board', String(i))} />)}
      <section className="tile fresh"><NewPanel only have={d.panels.map(p => p.title.toLowerCase())} fail={w.fail} load={load} most={d.panels.length < 3 ? 4 : 0} /></section></div>
  </aside>
}

export function HomePage({ tab, ...w }: Ways & { tab: string }) {
  const { d, load } = useHome(w), { fail, openChat, go } = w
  if (!d) return <div className="page wide board"><h1>Home</h1><p className="hint" role="status">Loading…</p></div>
  const big = d.panels.find(p => p.kind === 'app' && String(p.id) === tab)
  if (big) return <Whole key={big.id} id={big.id} beat={w.beat} fail={fail} openChat={openChat} back={() => go('board')} />
  return <div className="page wide board"><h1>Home</h1>
    <Acts cards={d.cards} load={load} {...w} />
    <NewPanel have={d.panels.map(p => p.title.toLowerCase())} fail={fail} load={load} most={d.panels.length < 4 ? 6 : 0} />
    {d.panels.length > 0 ? <div className="tiles">{d.panels.map(p => <PanelTile key={p.id} p={p} fail={fail} load={load} openChat={openChat} open={i => go('board', String(i))} />)}</div>
      : <div className="card"><h2><ListChecks size={17} /> Nothing here yet</h2><p>A panel keeps something in sight: the weather, a list to tick off, a counter for each day, or any question that I ask again for you. It can also be a small app of your own, such as “track my workouts with exercise, sets and weight”. Press an example, or use the grid button under an answer to keep it here.</p></div>}
  </div>
}
