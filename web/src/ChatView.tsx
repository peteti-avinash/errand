import { ArrowUp, Blocks, Check, LayoutGrid, ChevronDown, Copy, Globe, Hand, KeyRound, ListPlus, Repeat, MessageSquare, Paperclip, RotateCcw, BookOpen, Sparkles, Square, ThumbsDown, ThumbsUp, TriangleAlert, Volume2, X, Folder } from 'lucide-react'
import { memo, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import Markdown, { type Components } from 'react-markdown'
import { BatchCard } from './Batch'
import { Drawn, Sheet } from './Chart'
import { aloud, nowRead, onVoice } from './aloud'
import { FlashCards } from './Flash'
import { QuizCard } from './Quiz'
import { FeatureCard } from './Features'
import { PanelIn } from './Home'
import remarkGfm from 'remark-gfm'
import { api, money, type Message, type State, type Step } from './api'
import { Ask, Question, YourTurn } from './Ask'
import type { Draft } from './App'
import { Bullet, host, line, linked, pickNext } from './bits'
import { Chip, Found, Goes, Made, SaveAs, upload, type Attached } from './Files'
import { after, Onward } from './Next'
import type { Fail } from './Pages'
import type { Idea } from './Town'
import { Slides } from './Slides'
import { stopsOf, Trip } from './Trip'

const MODES = [['auto', 'Auto', Sparkles, 'I decide whether a website is needed'], ['browse', 'Browser', Globe, 'Always work on the web'], ['chat', 'Chat only', MessageSquare, 'Answer without opening anything']] as const

const PARTS: Components = { img: () => null, a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer noopener">{children}</a>, table: ({ node, children }) => <Sheet node={node}>{children}</Sheet> }
const GFM = [remarkGfm]
export const Text = ({ children, chart }: { children: string; chart?: string }) => (
  <Drawn.Provider value={chart}><div className="md"><Markdown remarkPlugins={GFM} components={PARTS}>{children}</Markdown></div></Drawn.Provider>)

/** After a thumbs-down: one line that Errand keeps to from now on. */
function Teach({ run, retry, close }: { run: number; retry?: { current: () => void }; close: () => void }) {
  const [text, setText] = useState(''), [every, setEvery] = useState(false), [state, setState] = useState(''), saved = state === 'saved'
  if (saved) return <div className="teach" role="status"><Check size={15} /><span>I will keep to that. You can change it on the Memory page.</span>{retry && <button className="btn" onClick={() => retry.current()}><RotateCcw size={15} />Try again</button>}</div>
  return <form className="teach" onSubmit={e => { e.preventDefault(); api(`/runs/${run}/lesson`, 'POST', { text, every }).then(() => setState('saved')).catch(e => setState((e as Error).message)) }}>
    <label>What should I do differently next time?<input autoFocus value={text} maxLength={300} placeholder="For example: only new ones, not refurbished" onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === 'Escape') close() }} /></label>
    <div><label className="tick"><input type="checkbox" checked={every} onChange={e => setEvery(e.target.checked)} />For every task, not only ones like this</label><button type="button" className="btn quiet" onClick={close}>Not now</button><button className="btn main" disabled={!text.trim()}>Save</button></div>
    {state && <small role="alert">{state}</small>}</form>
}

/** The browser's own print window can save a PDF, so nothing has to be installed. The style sheet hides everything but this answer. */
export function print(from: HTMLElement) {
  const a = from.closest('article'), was = document.title
  if (!a) return
  const shut = [...a.querySelectorAll<HTMLDetailsElement>('details:not([open])')]
  shut.forEach(d => { d.open = true })
  a.classList.add('paper')
  document.documentElement.classList.add('printing')
  document.title = (document.querySelector('.top h1, .top b')?.textContent || 'Errand').slice(0, 80)
  try { window.print() } finally { shut.forEach(d => { d.open = false }); a.classList.remove('paper'); document.documentElement.classList.remove('printing'); document.title = was }
}

function Receipt({ m, teach, retry, read }: { m: Message; teach: boolean; retry?: { current: () => void }; read?: (id: number) => void }) {
  const [open, setOpen] = useState(false), [steps, setSteps] = useState<Step[] | null>(null), [rate, setRate] = useState<number | null>(null), [copied, setCopied] = useState(false), [asking, setAsking] = useState(false)
  const { run, decisions = [], model, local, status, sites = [], seconds, account, skill } = m.meta
  useEffect(() => { if (open && !steps) api(`/runs/${run}`).then(r => { setSteps(r.steps); setRate(r.run?.rating ?? null) }).catch(() => setSteps([])) }, [open])
  const vote = (v: number) => { const n = rate === v ? null : v; setRate(n); api(`/runs/${run}/rate`, 'POST', { rating: n }).catch(() => {}); setAsking(teach && n === -1) }
  const loud = useSyncExternalStore(onVoice, nowRead) === m.id, [wrong, setWrong] = useState('')
  const [kept, setKept] = useState(''), here = useRef<HTMLSpanElement>(null)
  const copy = () => navigator.clipboard.writeText(m.content).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1600) }).catch(() => {})
  const stops = sites.length ? sites : steps ? stopsOf(steps) : []
  return (
    <div className="receipt">
      {decisions.map((d, i) => { const yes = ['approved', 'always'].includes(d.status); return <div key={i} className={'mark ' + (d.status === 'takeover' ? 'you' : yes ? 'yes' : 'no')}>
        {d.status === 'takeover' ? <Hand size={14} /> : yes ? <Check size={14} /> : <X size={14} />}
        <span>{d.summary.replace(/^Press [\w ]*?"(.*)"$/, 'Press “$1”')}{d.amount && d.currency ? `, ${money(d.amount, d.currency)}` : ''}: {({ approved: 'you allowed it', always: 'always allowed on this site', blocked: d.why ?? 'blocked', expired: 'no answer', refused: 'you refused', takeover: 'you took over' } as any)[d.status]}</span></div> })}
      <div className="line">
        {run && <button className="pill" aria-expanded={open} onClick={() => setOpen(!open)}>{stops.slice(0, 4).map((s, i) => <Bullet key={i} site={s} size={18} />)}{open ? 'Hide steps' : 'Show steps'}<ChevronDown size={14} className={open ? 'up' : ''} /></button>}
        {read && !m.meta.quiz && !m.meta.flash && m.content.length >= 900 && <button className="pill" onClick={() => read(m.id)}><BookOpen size={14} />Open as a page</button>}
        {status === 'unfinished' && <span className="warn"><TriangleAlert size={13} />Not finished</span>}
        <span>{[skill ? `Skill: ${skill.replace(/-/g, ' ')}` : '', account, seconds ? `${Math.max(1, Math.round(seconds))} s` : '', model ? model + (local ? '' : ' (cloud)') : ''].filter(Boolean).join(' · ')}</span>
        <span className="tools">
          <button className={'icon' + (loud ? ' on' : '')} aria-pressed={loud} aria-label="Read aloud" title={wrong || (loud ? 'Stop reading' : 'Read aloud')} onClick={() => aloud(m.id, setWrong)}>{loud ? <Square size={14} /> : <Volume2 size={15} />}</button>
          <button className="icon" aria-label="Copy the answer" title="Copy" onClick={copy}>{copied ? <Check size={15} /> : <Copy size={15} />}</button>
          {m.content.length > 200 && <span ref={here}><SaveAs m={m} print={() => here.current && print(here.current)} /></span>}
          <button className={'icon' + (kept ? ' on' : '')} aria-label="Keep on my Home page" title={kept || 'Keep on my Home page'} onClick={() => api<{ title: string }>('/panels', 'POST', { message: m.id }).then(p => setKept(`“${p.title}” is on your Home page`)).catch(e => setKept(e.message))}>{kept ? <Check size={15} /> : <LayoutGrid size={15} />}</button>
          {run && <><button className={'icon' + (rate === 1 ? ' on' : '')} aria-label="Went well" title="Went well" onClick={() => vote(1)}><ThumbsUp size={15} /></button>
            <button className={'icon' + (rate === -1 ? ' on' : '')} aria-label="Went badly" title="Went badly" onClick={() => vote(-1)}><ThumbsDown size={15} /></button></>}</span>
      </div>
      {asking && run && <Teach run={run} retry={retry} close={() => setAsking(false)} />}
      {open && (steps ? <Trip steps={steps} /> : <p className="hint">Loading…</p>)}
    </div>)
}

// One press instead of a walk through Settings: Errand tries the models of this service and takes a good one that answers at once
function Quicker({ pid, openSettings }: { pid?: string; openSettings: () => void }) {
  const [now, setNow] = useState('')
  if (now === 'busy') return <span role="status">Trying its models…</span>
  if (now === 'failed') return <>None of its other models answered. <button className="link" onClick={openSettings}>Open settings</button></>
  if (now) return <span role="status">From now on I use {now}.</span>
  return <button className="link" onClick={async () => {
    if (!pid) return openSettings()
    setNow('busy')
    try { setNow((await api<{ model: string }>(`/providers/${pid}/quicker`, 'POST')).model) } catch { setNow('failed') }
  }}>Use a quicker model</button>
}

/** Under an answer that ended at a sign-in: one press opens the right window for the right account. */
function SignIn({ to }: { to: { account: number; name: string; address: string } }) {
  const [now, setNow] = useState(''), site = to.address === 'accounts.google.com' ? 'Google' : to.address.replace(/^www\./, '')
  return <p className="signin">{now === 'open' ? <><span role="status">Sign in in the window that opened.</span><button className="btn main" onClick={() => api('/control', 'POST', { to: 'agent' }).then(() => setNow('done')).catch(e => setNow(e.message))}><Check size={15} />I’m signed in</button></>
    : now === 'done' ? <span role="status">Good. I keep that sign-in for {to.name}. Now ask me again.</span>
      : <><button className="btn main" onClick={() => api('/signin', 'POST', { address: to.address, account: to.account }).then(() => setNow('open')).catch(e => setNow(e.message))}><KeyRound size={15} />Sign in to {site} as {to.name}</button>{now && <span role="alert">{now}</span>}</>}</p>
}

/** One message. It is drawn once: typing below a long chat must not draw all of it again. */
const Entry = memo(({ m, openSettings, teach, retry, say, fail, read, open }: { read: (id: number) => void; open: { current: (id: number) => void }; m: Message; fail: Fail; openSettings: () => void; teach: boolean; retry?: { current: () => void }; say: { current: (t: string) => void } }) => (
  <article data-m={m.id} className={m.role + (m.meta.error ? ' bad' : '')}>
    {m.role === 'user' ? <p>{m.meta.files && <span className="files">{m.meta.files.map(f => <Chip key={f.id} f={f} />)}</span>}{m.meta.loop && <Repeat size={14} aria-label="From a loop" />}{m.content}</p> : <>{m.meta.to && <p className="about">About “{m.meta.to}”</p>}{m.meta.error ? <div className="oops"><TriangleAlert size={18} /><Text>{linked(m.content, m.meta.links, m.meta.sources)}</Text></div> : m.meta.quiz || m.meta.flash ? null : m.meta.file?.kind === 'pptx' ? <Slides id={m.meta.file.of ?? m.id} fold={!m.meta.file.of}><Text>{m.content}</Text></Slides> : <Text chart={m.meta.chart}>{linked(m.content, m.meta.links, m.meta.sources)}</Text>}</>}
    {m.meta.signin && <SignIn to={m.meta.signin} />}
    {m.meta.care && <p className="care" role="note"><TriangleAlert size={17} />{m.meta.care}</p>}
    {m.meta.file && <Made m={m} />}
    {!!m.meta.found?.length && <Found id={m.id} rows={m.meta.found} />}
    {m.meta.flash && <FlashCards flash={m.meta.flash} />}
    {m.meta.quiz && <QuizCard id={m.id} quiz={m.meta.quiz} say={t => say.current(t)} />}
    {m.meta.batch && <BatchCard id={m.id} open={c => open.current(c)} fail={fail} />}
    {m.meta.panel && <PanelIn id={m.meta.panel} fail={fail} />}
    {m.meta.feature && <FeatureCard id={m.meta.feature} beat={m.id} fail={fail} />}
    {m.meta.made && <p className="made"><Blocks size={14} />Answered by “{m.meta.made.title}”, a feature I wrote</p>}
    {m.meta.tries && <div className="chips tries" role="group" aria-label="Examples to try">{m.meta.tries.map(t => <button key={t} className="chip" onClick={() => say.current(t)}>{t}</button>)}</div>}
    {m.meta.chip && <p className="about">{m.meta.chip}</p>}
    {m.meta.source && <p className="about">Source: <a href={m.meta.source.url} target="_blank" rel="noreferrer noopener">{m.meta.source.name}</a></p>}
    {m.meta.slow && <p className="about">{m.meta.who} needed about {m.meta.slow} s for each step. <Quicker pid={m.meta.provider} openSettings={openSettings} /></p>}
    {m.meta.error && ['auth', 'setup', 'limit', 'network', 'missing', 'slow'].includes(m.meta.error) && <button className="btn" onClick={openSettings}>Open settings</button>}
    {m.role === 'assistant' && !m.meta.error && (m.meta.run || m.meta.model) && <Receipt m={m} teach={teach} retry={retry} read={read} />}
    {m.meta.error && m.meta.run && <Receipt m={m} teach={teach} retry={retry} />}
  </article>), (a, b) => a.m === b.m)
const MANY = 60

export function ChatView({ read, st, chat, msgs, typing, status, steps, send, openChat, fail, openSettings, draft, clearDraft, kept, ideas, into, leave, jump, jumped }: { read: (id: number) => void; jump: number | null; jumped: () => void; into?: { id: number; name: string }; leave: () => void; ideas: Idea[]; kept: Record<string, Draft>; draft: string; clearDraft: () => void; st: State; chat: number | null; msgs: Message[]; typing: string; status: string
  steps: Record<number, Step[]>; send: (t: string, m: string, files?: number[]) => Promise<void>; openChat: (id: number | null) => void; fail: (e: unknown) => void; openSettings: () => void }) {
  const [more, setMore] = useState(0), hidden = Math.max(0, msgs.length - MANY - more)
  const me = chat ?? 'new', [text, setText] = useState(kept[me]?.text ?? ''), [mode, setMode] = useState(kept[me]?.mode ?? 'auto'), thread = useRef<HTMLDivElement>(null), follow = useRef(true), box = useRef<HTMLTextAreaElement>(null)
  const [files, setFiles] = useState<Attached[]>(kept[me]?.files ?? []), [loading, setLoading] = useState(0), [over, setOver] = useState(false), chooser = useRef<HTMLInputElement>(null)
  useEffect(() => { kept[me] = { text, mode, files } }, [text, mode, files])
  const add = async (list: Iterable<File>) => {
    if (!st.attach) return
    for (const f of [...list].slice(0, 8)) {
      setLoading(n => n + 1)
      try { const a = await upload(f); setFiles(x => [...x, a].slice(0, 8)) } catch (e) { fail(e) } finally { setLoading(n => n - 1) }
    }
    box.current?.focus()
  }
  useEffect(() => { if (draft) { setText(draft); clearDraft(); box.current?.focus() } }, [draft])
  const hits = /^\/[\w-]*$/.test(text) ? st.skills.filter(s => s.name.includes(text.slice(1).toLowerCase())) : [], [at, setAt] = useState(0), sel = Math.min(at, hits.length - 1)
  const take = (n: string) => { setText(`/${n} `); setAt(0); box.current?.focus() }
  const busy = chat !== null && st.busy.includes(chat), run = st.run && st.run.chat === chat ? st.run : null
  const asks = st.approvals.filter(a => a.chat === chat), live = run?.id ? steps[run.id] ?? [] : [], plan = (live.find(s => s.kind === 'plan')?.data.steps ?? []) as string[], home = chat === null && !msgs.length
  useLayoutEffect(() => { const t = thread.current; if (t && follow.current) t.scrollTop = t.scrollHeight }, [msgs.length, typing, live.length, asks.length, status, run?.status])  // stays put while you read further up
  const latest = msgs[msgs.length - 1]
  const wrote = useRef(false)
  useLayoutEffect(() => { if (typing) wrote.current = true }, [typing])
  useLayoutEffect(() => {  // a long answer that comes all at once is shown from its beginning, not from its end
    const t = thread.current, e = latest?.role === 'assistant' && t?.querySelector<HTMLElement>(`article[data-m="${latest.id}"]`), all = wrote.current
    wrote.current = false
    if (t && e && !all && follow.current && Date.now() / 1000 - latest!.created < 20 && e.offsetHeight > t.clientHeight * .8) { t.scrollTop += e.getBoundingClientRect().top - t.getBoundingClientRect().top - 14; follow.current = false }
  }, [latest?.id])
  useLayoutEffect(() => { const t = thread.current; if (t && latest?.role === 'user') { follow.current = true; t.scrollTop = t.scrollHeight } }, [latest?.id])
  useEffect(() => {  // to the message that a search found
    const i = jump ? msgs.findIndex(m => m.id === jump) : -1
    if (i < 0) return
    if (i < hidden) return setMore(msgs.length - MANY - i + 3)
    const el = thread.current?.querySelector(`[data-m="${jump}"]`)
    if (el) { follow.current = false; el.scrollIntoView({ block: 'center' }); el.classList.add('found'); jumped() }
  }, [jump, msgs, hidden])
  useEffect(() => { if (matchMedia('(pointer: fine)').matches) box.current?.focus() }, [])  // on a phone the keyboard would cover the page
  useEffect(() => { const b = box.current; if (b) { b.style.height = 'auto'; b.style.height = Math.min(b.scrollHeight, 180) + 'px' } }, [text])
  useEffect(() => {  // a file that Errand found on this computer
    const add = (e: Event) => { setFiles(x => [...x, (e as CustomEvent<Attached>).detail].slice(0, 8)); document.querySelector<HTMLTextAreaElement>('.composer textarea')?.focus() }
    addEventListener('errand-file', add); return () => removeEventListener('errand-file', add)
  }, [])
  const go = async (t = text, m = mode, with_ = files) => { if (loading || (!t.trim() && !with_.length)) return; setText(''); setFiles([]); try { await send(t, m, with_.map(f => f.id)) } catch (e) { setText(t); setFiles(with_); fail(e) } }
  const place = st.chats.find(c => c.id === chat)?.page, site = place ? host(place) : '', recent = home ? st.chats[0] : undefined
  const last = msgs[msgs.length - 1], asked = msgs.filter(m => m.role === 'user').pop()
  const next = busy ? st.queued?.[chat!] ?? [] : []
  const again = !busy && asked && (last?.role === 'user' ? Date.now() / 1000 - last.created > 8 : last?.role === 'assistant') && (last!.role === 'user' || last!.meta.stopped || last!.meta.error || ['unfinished', 'stopped', 'failed'].includes(last!.meta.status ?? ''))
  const retry = useRef(() => {}), say = useRef((_: string) => {}), open_ = useRef((_: number) => {})
  open_.current = openChat
  say.current = t => { go(t, mode, []) }
  retry.current = () => { if (asked) go(asked.content, last!.meta.run ? 'browse' : mode, asked.meta.files ?? []) }
  const composer = (
    <form className={'composer' + (over ? ' over' : '')} onDragOver={e => { if (st.attach && e.dataTransfer.types.includes('Files')) { e.preventDefault(); setOver(true) } }} onDragLeave={() => setOver(false)} onDrop={e => { if (e.dataTransfer.files.length) { e.preventDefault(); setOver(false); add(e.dataTransfer.files) } }}
      onPaste={e => { if (st.attach && e.clipboardData.files.length) { e.preventDefault(); add(e.clipboardData.files) } }} onPointerDown={e => { if (e.target === e.currentTarget) { e.preventDefault(); box.current?.focus() } }} onSubmit={e => { e.preventDefault(); go() }}>
      {hits.length > 0 && <div id="slash" className="slash" role="listbox" aria-label="Skills">{hits.map((s, i) => <button type="button" role="option" id={`slash-${i}`} tabIndex={-1} aria-selected={i === sel} key={s.name} className={i === sel ? 'on' : ''} ref={el => { if (i === sel) el?.scrollIntoView({ block: 'nearest' }) }} onPointerEnter={() => setAt(i)} onClick={() => take(s.name)}><b>/{s.name}</b><small>{s.description}</small></button>)}</div>}
      {(files.length > 0 || loading > 0) && <div className="files" aria-live="polite">{files.map(f => <Chip key={f.id} f={f} drop={() => { setFiles(x => x.filter(y => y.id !== f.id)); api('/attach/' + f.id, 'DELETE').catch(() => {}) }} />)}{loading > 0 && <span className="file"><i className="spin" />Reading…</span>}{files.length > 0 && <Goes st={st} files={files} />}</div>}
      {home && into && <div className="files"><span className="file"><Folder size={15} /><span>{into.name}</span><button type="button" aria-label={`Not in ${into.name}`} title="Not in this project" onClick={leave}><X size={13} /></button></span></div>}
      <textarea ref={box} rows={home ? 2 : 1} value={text} aria-label="Message" aria-autocomplete="list" aria-expanded={hits.length > 0} aria-controls="slash" aria-activedescendant={hits.length ? `slash-${sel}` : undefined} placeholder={run?.status === 'question' ? 'Your answer…' : busy ? 'Add a detail, or ask for the next thing…' : home ? 'Compare prices, look something up, fill in a form… Type / for skills' : site ? `What next? I carry on from ${site}…` : 'Ask a follow-up or give me something new…'}
        onChange={e => setText(e.target.value)} onKeyDown={e => { if (hits.length) { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); return setAt((sel + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length) } if (e.key === 'Tab' || (e.key === 'Enter' && !e.shiftKey)) { e.preventDefault(); return take(hits[sel].name) } } if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); go() } }} />
      <div className="under">
        {busy ? <span className="seg" /> : <div className="seg" role="radiogroup" aria-label="How to work" onKeyDown={pickNext}>{MODES.map(([k, l, I, why]) => <button type="button" role="radio" aria-checked={mode === k} tabIndex={mode === k ? 0 : -1} key={k} title={why} className={mode === k ? 'on' : ''} onClick={() => setMode(k)}><I size={14} />{l}</button>)}</div>}
        {busy && <button type="button" className="btn stop" onClick={() => api('/stop/' + chat, 'POST').catch(fail)}><Square size={11} fill="currentColor" />Stop</button>}
        {!!st.attach && <button type="button" className="icon attach" aria-label="Attach a photo or a file" title="Attach a photo, PDF, Word, Excel or text file" onClick={() => chooser.current?.click()}><Paperclip size={18} /></button>}
        {!!st.attach && <input ref={chooser} type="file" hidden multiple aria-label="Files to attach" onChange={e => { const l = [...(e.target.files ?? [])]; e.target.value = ''; add(l) }} />}
        <button className="send" aria-label="Send" disabled={!!loading || (!text.trim() && !files.length)}><ArrowUp size={19} strokeWidth={2.4} /></button>
      </div>
    </form>)
  if (home && !busy) return (
    <div className="home">
      <div className="hero">
        <h1>Where shall I go for you?</h1>
        <p>I open the websites and do the work while you watch. Before I pay, send, book or delete, I ask you.</p>
        {composer}
        {recent && Date.now() / 1000 - recent.updated < 43200 && <button className="carry" style={line(recent.page ? host(recent.page) : undefined)} onClick={() => openChat(recent.id)}>{recent.page && <Bullet site={host(recent.page)} size={20} />}<span>Carry on with “{recent.title}”</span></button>}
        <div className="ideas">{ideas.map(i => <button key={i.text} onClick={() => i.chat ? openChat(i.chat) : go(i.text, i.mode, [])}>{i.text}</button>)}</div>
      </div>
    </div>)
  return (
    <div className="chat">
      <div className="thread" ref={thread} onScroll={e => { const t = e.currentTarget; follow.current = t.scrollHeight - t.scrollTop - t.clientHeight < 60 }}>
        {hidden > 0 && <button className="btn quiet older" onClick={() => { follow.current = false; setMore(n => n + 200) }}>Show {Math.min(hidden, 200)} earlier messages</button>}
        {msgs.slice(hidden).map(m => <Entry read={read} open={open_} fail={fail} key={m.id} m={m} openSettings={openSettings} teach={!!st.lessons} say={say} retry={m === last && !busy ? retry : undefined} />)}
        {typing && <article className="assistant"><Text>{typing.replace(/<think>[\s\S]*?(<\/think>|$)/, '')}</Text></article>}
        {busy && run && live.length > 0 && <article className="assistant">{plan.length > 1 && <ol className="plan" aria-label="The plan">{plan.map((p, i) => <li key={i}>{p}</li>)}</ol>}<Trip steps={live} live={run.status === 'running'} /></article>}
        {busy && !typing && (!run || !live.length || status) && <p className="wait"><i className="spin" /><span className="shimmer">{status || (run ? 'Planning the route…' : 'Thinking…')}</span></p>}
        {next.map((t, i) => <p className="next" key={i}><ListPlus size={14} />Next: {t}</p>)}
        {again && <button className="btn again" onClick={() => go(asked.content, last!.meta.run ? 'browse' : mode, asked.meta.files ?? [])}><RotateCcw size={15} />Try again</button>}
        {!busy && asked && last?.role === 'assistant' && <Onward steps={again ? [] : after(last, asked, !!place, st.loops.some(l => l.chat_id === chat && !!l.active))} go={s => go(s.text, s.mode, [])} change={() => { setText(asked.content); setFiles(asked.meta.files ?? []); box.current?.focus() }} />}
      </div>
      <div className="dock">
        {asks.map(a => <Ask key={a.id} a={a} currency={st.settings.spending.currency} fail={fail} />)}
        {run?.status === 'question' && <Question run={run} />}
        {run?.status === 'yours' && <YourTurn run={run} signing={st.signing} account={st.accounts.length > 1 ? (st.accounts.find(a => a.id === (st.chats.find(c => c.id === run.chat)?.account ?? st.account))?.name) : undefined} fail={fail} />}
        {st.loops.filter(l => l.chat_id === chat).slice(-3).map(l => <div className="loopbar" key={l.id}><Repeat size={15} /><span><b>{l.task}</b> {l.active ? `${l.often} · next ${l.next * 1000 < Date.now() + 5000 ? 'now' : new Date(l.next * 1000).toLocaleString(undefined, { ...(l.next * 1000 - Date.now() > 72e6 ? { weekday: 'short' } : {}), hour: '2-digit', minute: '2-digit' })}` : 'stopped'}</span>
          <button className="btn quiet" onClick={() => api('/loops/' + l.id, 'PUT', { active: !l.active }).catch(fail)}>{l.active ? 'Stop' : 'Start again'}</button></div>)}
        {composer}
      </div>
    </div>)
}
