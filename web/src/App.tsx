import { BookOpen, LayoutGrid, Menu, MessageSquare, Monitor, PanelRight } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { aloud, hush } from './aloud'
import { api, gone, setCommand, type Approval, type Message, type Run, type State, type Step } from './api'
import type { Attached } from './Files'
import { ChatView } from './ChatView'
import { ImprovePage } from './Improve'
import { Live, type Point } from './Live'
import { Page } from './Page'
import { Activity, Memory } from './Pages'
import { Heading, ProjectPage } from './Projects'
import { Rail, type View } from './Rail'
import { ready, Ring, type Due } from './Ring'
import { LoopsPage, SkillsPage } from './Skills'
import { SettingsPage } from './Settings'
import { isGlass, keep, lookFor, onSystemChange } from './looks'
import { HomePage, Side } from './Home'
import { useIdeas } from './Next'
import { Town } from './Town'
import { morph } from './bits'
import { stopsOf } from './Trip'

const VIEWS: View[] = ['chat', 'board', 'project', 'skills', 'loops', 'memory', 'improve', 'activity', 'settings']
/** The address says what is open, so the Back button, a reload and a second tab all work: #/chat/3, #/settings/keys */
const place = () => { const [v, x = ''] = location.hash.replace(/^#\/?/, '').split('/'); return { view: VIEWS.find(k => k === v) ?? 'chat' as View, chat: v === 'chat' ? Number(x) || null : null, tab: v === 'settings' || v === 'project' || v === 'board' ? x : '' } }
const MINE = /[\w.-]+\.js$/.exec(document.querySelector<HTMLScriptElement>('script[type=module]')?.src ?? '')?.[0] ?? ''
const FIRST = place().chat ?? (location.hash ? null : Number(sessionStorage.getItem('chat')) || null)  // the chat that was open before a reload
export type Draft = { text: string; mode: string; files?: Attached[] }

export function App() {
  const [st, setSt] = useState<State | null>(null)
  const [error, setError] = useState('')
  const [view, setView] = useState<View>(place().view), [tab, setTab] = useState(place().tab), [beat, setBeat] = useState(0), [draft, setDraft] = useState('')
  const [chat, setChat] = useState<number | null>(FIRST)
  const [msgs, setMsgs] = useState<Message[]>([])
  const [typing, setTyping] = useState<Record<number, string>>({})
  const [status, setStatus] = useState<Record<number, string>>({})
  const [steps, setSteps] = useState<Record<number, Step[]>>({})
  const [point, setPoint] = useState<Point | null>(null)
  const [toast, setToast] = useState<{ text: string; undo?: () => void } | null>(null)
  const [phone, setPhone] = useState<'chat' | 'live'>('chat')
  const lastRun = useRef<number | null>(null)  // its route stays on the panel after it ended
  const [page, setPage] = useState<number | null>(null), read = useCallback((id: number) => { setPage(id); setPhone('live') }, [])  // a long answer that is open beside the chat
  const [stage, setStage] = useState(false), [shut, setShut] = useState<number | null>(null)  // the browser panel; the run you closed it for
  const [slim, setSlim] = useState<boolean | null>(null), [menu, setMenu] = useState(false), [wide, setWide] = useState(innerWidth)
  const [into, setInto] = useState<number | null>(null)  // the project that the next new errand belongs to
  const [due, setDue] = useState<Due[]>([]), [jump, setJump] = useState<number | null>(null)  // reminders that ring; the message to scroll to
  const cur = useRef<number | null>(FIRST)  // the chat that is open, or about to open once its messages are here

  const load = useCallback(async () => {
    try {
      const got = await api<Partial<State>>('/state')
      const s = { accounts: [{ id: 1, name: 'Account 1' }], account: 1, signing: false, skills: [], loops: [], page: '', command: '', ...got, old: got.old ?? true } as State  // an older program does not send all of it
      setCommand(s.command)
      if (s.page && MINE && s.page !== MINE && sessionStorage.getItem('fresh') !== s.page) { sessionStorage.setItem('fresh', s.page); return location.reload() }  // the program was updated, so this page is an old one
      setSt(s)
      setError('')
      if (s.run?.id) {
        const r = await api('/runs/' + s.run.id)
        setSteps(x => ({ ...x, [s.run!.id!]: r.steps }))
      }
    } catch (e) { setError((e as Error).message) }
  }, [])
  const patch = (f: (s: State) => Partial<State>) => setSt(s => (s ? { ...s, ...f(s) } : s))

  useEffect(() => {
    let ws: WebSocket, stop = false, timer = 0
    const connect = () => {
      ws = new WebSocket(`ws://${location.host}/ws`)
      ws.onopen = () => { load(); if (cur.current) openChat(cur.current, false) }  // a reload keeps your place
      ws.onclose = () => { if (!stop) { setError(gone()); timer = window.setTimeout(connect, 2000) } }
      ws.onmessage = ev => {
        const e = JSON.parse(ev.data)
        if (e.type === 'message') {
          const m: Message = e.message
          if (m.chat_id === cur.current) setMsgs(x => (x.some(y => y.id === m.id) ? x.map(y => (y.id === m.id ? m : y)) : [...x, m]))
          if (m.meta.aloud !== undefined && m.chat_id === cur.current) { if (m.meta.aloud) aloud(m.meta.aloud, t => setToast({ text: t })); else hush() }
          if (m.meta.remind) setDue(x => [...x.filter(d => d.text !== m.meta.remind), { id: m.id, chat: m.chat_id, text: m.meta.remind! }].slice(-3))
          if (m.role === 'assistant') { setTyping(t => ({ ...t, [m.chat_id]: '' })); setStatus(t => ({ ...t, [m.chat_id]: '' })) }
        } else if (e.type === 'delta') setTyping(t => ({ ...t, [e.chat]: (t[e.chat] ?? '') + e.text }))
        else if (e.type === 'gone') setMsgs(x => x.filter(m => !e.ids.includes(m.id)))
        else if (e.type === 'retract') setTyping(t => ({ ...t, [e.chat]: '' }))
        else if (e.type === 'status') setStatus(t => ({ ...t, [e.chat]: e.text }))
        else if (e.type === 'busy') patch(s => ({ busy: e.on ? [...new Set([...s.busy, e.chat])] : s.busy.filter(c => c !== e.chat) }))
        else if (e.type === 'queued') patch(s => ({ queued: { ...s.queued, [e.chat]: e.items } }))
        else if (e.type === 'run') patch(() => ({ run: ['done', 'failed', 'stopped', 'unfinished', 'idle'].includes(e.status) ? null : (e as Run), control: e.control, browser: true }))
        else if (e.type === 'step') setSteps(x => ({ ...x, [e.run]: [...(x[e.run] ?? []), e] }))
        else if (e.type === 'point') setPoint(p => ({ x: e.x, y: e.y, n: (p?.n ?? 0) + 1 }))
        else if (e.type === 'approval') patch(s => ({ approvals: [...s.approvals, e as Approval] }))
        else if (e.type === 'approval_done') patch(s => ({ approvals: s.approvals.filter(a => a.id !== e.id) }))
        else if (e.type === 'remembered') setToast({ text: `Saved to memory: ${e.text}`, undo: () => api('/memories/' + e.id, 'DELETE') })
        else if (e.type === 'loops' || e.type === 'improve' || e.type === 'home') { setBeat(n => n + 1); load() }
        else if (e.type === 'browser') patch(() => ({ browser: e.on }))
        else if (e.type === 'want') patch(() => ({ want: e.want }))
        else if (e.type === 'signing') patch(() => ({ signing: e.on }))
        else if (e.type === 'deleted') { if (cur.current === e.chat) openChat(null) }
        else if (e.type === 'chats' || e.type === 'settings') load()
      }
    }
    connect()
    return () => { stop = true; clearTimeout(timer); ws.close() }
  }, [load])

  useEffect(() => { addEventListener('pointerdown', ready, { once: true }); addEventListener('keydown', ready, { once: true }) }, [])
  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey || (e.target as HTMLElement).closest?.('.type, .live')) return  // the keys you press in the live browser are for the website
      if (!e.shiftKey && e.key.toLowerCase() === 'k') { e.preventDefault(); setSlim(false); if (innerWidth < 900) setMenu(true); setTimeout(() => document.querySelector<HTMLInputElement>('.find')?.focus(), 60) }
      else if (e.shiftKey && e.key.toLowerCase() === 'o') { e.preventDefault(); openChat(null) }
    }
    addEventListener('keydown', f)
    return () => removeEventListener('keydown', f)
  })
  useEffect(() => { const f = () => setWide(innerWidth); addEventListener('resize', f); return () => removeEventListener('resize', f) }, [])
  useEffect(() => { if (toast) { const t = setTimeout(() => setToast(null), 7000); return () => clearTimeout(t) } }, [toast])
  const [, redraw] = useState(0), look = lookFor(st?.settings.theme ?? localStorage.getItem('theme') ?? 'auto')  // the last one, so that a dark screen does not flash white while loading
  useEffect(() => { if (st) localStorage.setItem('theme', st.settings.theme) }, [st?.settings.theme])
  document.documentElement.dataset.look = look.id
  document.documentElement.toggleAttribute('data-glass', isGlass(look))
  useEffect(() => { document.querySelectorAll('meta[name=theme-color]').forEach(m => m.setAttribute('content', getComputedStyle(document.documentElement).getPropertyValue('--sky').trim())) }, [look.id])
  useEffect(() => onSystemChange(() => redraw(n => n + 1)), [])
  useEffect(() => { document.title = st?.approvals.length || st?.want || st?.run?.status === 'question' || st?.run?.status === 'yours' ? 'Your turn · Errand' : 'Errand' }, [st])

  // The browser panel opens by itself when a task starts here or you take over, and stays until you close it.
  const running = !!st?.run?.id && st.run.chat === chat && shut !== st.run.id
  useEffect(() => { if (running) { setStage(true); setPoint(null) } }, [running])
  useEffect(() => { if (st?.control === 'user') { setStage(true); if (!st.run?.id) setPhone('live') } }, [st?.control])

  // ---- the address of what is open
  const walk = (v: View, x: string | number | null = null) => { const h = v === 'chat' && !x ? '#/' : `#/${v}${x ? '/' + x : ''}`; if (h !== (location.hash || '#/')) history.pushState(null, '', h) }
  useEffect(() => {
    const f = () => { const p = place(); setTab(p.tab); if (p.view === 'chat') openChat(p.chat, true, false); else { setView(p.view); setPhone('chat'); setMenu(false) } }
    addEventListener('popstate', f)
    return () => removeEventListener('popstate', f)
  })
  const drafts = useRef<Record<string, Draft>>({})  // what was typed, and how to work, for each chat

  async function openChat(id: number | null, show = true, note = true) {
    if (show && note) walk('chat', id)
    if (show) setInto(null)
    if (show) { setView('chat'); setPhone('chat'); setMenu(false); if (id !== cur.current) setPage(null); if (id !== cur.current && st?.control !== 'user') { setStage(false); if (!st?.run?.id) lastRun.current = null } }
    cur.current = id
    sessionStorage.setItem('chat', String(id ?? ''))
    const m = id ? await api<Message[]>('/chats/' + id).catch(() => []) : []
    if (id && !m.length && !show) { cur.current = null; setChat(null); if (place().chat === id) history.replaceState(null, '', '#/'); return sessionStorage.removeItem('chat') }  // it was deleted
    if (cur.current === id) morph(() => { setChat(id); setMsgs(x => [...m, ...x.filter(y => y.chat_id === id && !m.some(z => z.id === y.id))]) })
  }
  const fail = (e: unknown) => setToast({ text: (e as Error).message })
  async function send(text: string, mode: string, files: number[] = []) {
    const r = await api<{ chat: number }>('/send', 'POST', { chat: cur.current, text, mode, ...(files.length ? { files } : {}), ...(into && !cur.current ? { project: into } : {}) })
    if (r.chat !== cur.current) { drafts.current[r.chat] = { text: '', mode }; openChat(r.chat) }
  }
  async function remove(id: number) {
    await api('/chats/' + id, 'DELETE').catch(fail)
    if (id === chat) openChat(null)
  }
  if (st?.run?.id) lastRun.current = st.run.id
  const use = (t: string) => { openChat(null); setDraft(t) }
  const go = (v: View, t = '') => { walk(v, t); setTab(t); setView(v); setPhone('chat'); setMenu(false) }
  const sayIn = (c: number | null, t: string) => api<{ chat: number }>('/send', 'POST', { chat: c, text: t, mode: 'auto' }).then(r => openChat(r.chat)).catch(fail)
  const [side, setSide] = useState(() => localStorage.getItem('side') !== 'off'), showSide = (on: boolean) => { setSide(on); localStorage.setItem('side', on ? 'on' : 'off') }
  const [restarting, setRestarting] = useState(false)
  const restart = () => { setRestarting(true); api('/restart', 'POST').catch(e => { setRestarting(false); fail(e) }) }

  const newest = st?.chats[0], ideas = useIdeas(!!st && view === 'chat' && chat === null, newest && Date.now() / 1000 - newest.updated < 43200 ? newest.id : undefined)  // the newest chat has its own button there

  if (!st) return <div className="splash"><img src="/favicon.svg" alt="" /><p>{error || 'Opening Errand…'}</p></div>
  const waiting = st.approvals.length > 0 || !!st.want || ['question', 'yours'].includes(st.run?.status ?? '')
  const paper = view === 'chat' && page !== null && msgs.some(m => m.id === page) ? page : null, open = view === 'chat' && (stage || running || paper !== null), small = wide <= 760, narrow = slim ?? (!small && (wide < 1000 || (!st.chats.length || (open && wide < 1640))))
  const beside = view === 'chat' && !open && wide >= 1240  // room for the panels next to the chat
  const home = view === 'chat' && chat === null && !msgs.length, trip = open && paper === null && st.control !== 'user' ? stopsOf(steps[st.run?.id ?? lastRun.current ?? 0] ?? []) : null
  const here = view === 'chat' ? st.chats.find(c => c.id === chat) : undefined
  return (
    <div className={`app view-${home ? 'home' : view} phone-${phone}${open ? ' with-live' : ''}${beside && side ? ' with-side' : ''}${menu ? ' menu' : ''}`}>
      <a className="skip" href="#main" onClick={e => { e.preventDefault(); document.querySelector<HTMLElement>('.composer textarea, .page h1, .page button')?.focus() }}>Skip the list</a>
      <Rail {...{ st, chat, view, tab, go, openChat, remove, fail }} jump={(c, m) => { setJump(m); openChat(c) }} slim={narrow && !small} toggle={() => (small ? setMenu(false) : setSlim(!narrow))} look={look} setLook={l => { keep(l); redraw(n => n + 1); api('/settings', 'PUT', { theme: l.theme }).then(load).catch(fail) }} />
      {menu && <button className="shade" aria-label="Close the list" onClick={() => setMenu(false)} />}
      <main className="mid" id="main">
        <header className="top"><button className="icon burger" aria-label="Errands and settings" onClick={() => setMenu(true)}><Menu size={20} /></button>{here ? <Heading key={here.id} chat={here} st={st} fail={fail} /> : <b />}
          {beside && !side && <button className="btn quiet peek" onClick={() => showSide(true)}><LayoutGrid size={16} /><span>Panels</span></button>}
          {view === 'chat' && (!open || paper !== null) && <button className="btn quiet peek" aria-label={st.run ? 'Show the browser' : 'Browser'} onClick={() => { setPage(null); setStage(true); setShut(null); setPhone('live') }}><PanelRight size={16} /><span>{st.run ? 'Show the browser' : 'Browser'}</span></button>}</header>
        {error && <div className="bar" role="alert">{restarting ? 'Starting the new version…' : error}</div>}
        {!error && st.locked && <div className="bar" role="status"><span>The keyring of this computer is locked, so saved API keys and logins can’t be used. Unlock it, then start Errand again. Nothing is lost.</span></div>}
        {!error && st.old && <div className="bar" role="status">{st.command ? <><span>Errand was updated. Restart it to use the new version.</span><button className="btn" disabled={restarting || st.busy.length > 0} onClick={restart}>{st.busy.length ? 'After this task' : 'Restart now'}</button></>
          : <span>Errand was updated, but the old version is still running. Press Ctrl+C in its terminal, then start it again.</span>}</div>}
        {view === 'chat' && <ChatView read={read} key={chat ?? 'new'} jump={jump} jumped={() => setJump(null)} ideas={ideas} st={st} chat={chat} msgs={msgs} typing={chat ? typing[chat] : ''} status={chat ? status[chat] : ''} steps={steps} into={st.projects?.find(p => p.id === into)} leave={() => setInto(null)} send={send} openChat={openChat} fail={fail} openSettings={() => go('settings', 'models')} draft={draft} clearDraft={() => setDraft('')} kept={drafts.current} />}
        {view === 'project' && <ProjectPage tab={tab} st={st} fail={fail} openChat={openChat} start={id => { openChat(null); setInto(id) }} go={id => go('project', id)} close={() => openChat(null)} />}
        {view === 'board' && <HomePage st={st} fail={fail} beat={beat} tab={tab} openChat={openChat} go={go} say={sayIn} />}
        {view === 'skills' && <SkillsPage fail={fail} use={use} />}
        {view === 'loops' && <LoopsPage fail={fail} openChat={openChat} use={use} beat={beat} />}
        {view === 'memory' && <Memory st={st} fail={fail} />}
        {view === 'improve' && <ImprovePage st={st} fail={fail} beat={beat} openChat={openChat} ask={t => { openChat(null); send(t, 'auto').catch(fail) }} />}
        {view === 'activity' && <Activity openChat={openChat} />}
        {view === 'settings' && <SettingsPage st={st} reload={load} fail={fail} tab={tab} setTab={t => go('settings', t)} ask={t => { openChat(null); send(t, 'auto').catch(fail) }} />}
      </main>
      {beside && side && <Side st={st} fail={fail} beat={beat} openChat={openChat} go={go} say={sayIn} close={() => showSide(false)} />}
      {paper !== null && <Page key={chat} msgs={msgs} id={paper} show={setPage} busy={chat !== null && st.busy.includes(chat)} send={t => send(t, 'auto').catch(e => { fail(e); throw e })} about={t => { setDraft(`About “${t}”: `); setPhone('chat') }} close={() => { setPage(null); setPhone('chat') }} />}
      {open && paper === null && <Live st={st} steps={steps[st.run?.id ?? lastRun.current ?? 0] ?? []} point={point} close={() => { if (st.control === 'user' && !st.run?.id) api('/control', 'POST', { to: 'agent' }).catch(fail); setStage(false); setShut(st.run?.id ?? null); setPhone('chat') }} fail={fail} />}
      {open && <div className="tabs">
        <button className={phone === 'chat' ? 'on' : ''} onClick={() => setPhone('chat')}><MessageSquare size={18} />Chat{waiting && phone === 'live' && <i className="dot hey" />}</button>
        <button className={phone === 'live' ? 'on' : ''} onClick={() => setPhone('live')}>{paper !== null ? <><BookOpen size={18} />Page</> : <><Monitor size={18} />Browser</>}</button>
      </div>}
      <Town look={look.id} ideas={home && !open && !isGlass(look) ? ideas : []} edge={small ? 0 : narrow ? 100 : 286} right={beside && side ? 340 : 0} pick={i => i.chat ? openChat(i.chat) : send(i.text, i.mode).catch(fail)} stops={trip} />
      <Ring due={due} done={d => setDue(x => x.filter(y => y !== d))} open={d => { setDue(x => x.filter(y => y !== d)); openChat(d.chat) }} later={d => { setDue(x => x.filter(y => y !== d)); api('/send', 'POST', { chat: d.chat, text: `remind me in 10 minutes ${/^(?:that|to|about)\b/i.test(d.text) ? '' : 'to '}${d.text}`, mode: 'auto' }).then(() => setToast({ text: 'I remind you again in 10 minutes.' })).catch(fail) }} />
      {toast && <div className="toast" role="status">{toast.text}{toast.undo && <button onClick={() => { toast.undo!(); setToast(null) }}>Undo</button>}</div>}
    </div>)
}
