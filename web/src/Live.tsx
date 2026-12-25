import { ArrowLeft, Hand, KeyRound, Play, RotateCw, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, type State, type Step, type Want } from './api'
import { Bullet, line } from './bits'
import { say, stopsOf } from './Trip'

const KEYS = new Set(['Enter', 'Tab', 'Backspace', 'Delete', 'Escape', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Home', 'End', 'PageUp', 'PageDown'])
const SAY: Record<string, [string, string]> = { running: ['Working', 'go'], waiting: ['Waiting for your OK', 'hey'], question: ['Has a question for you', 'hey'], yours: ['You are driving', 'you'] }
export type Point = { x: number; y: number; n: number }

/** Chrome's own windows for files and questions do not open in here, so Errand shows them. */
function Wants({ want, fail }: { want: Want; fail: (e: unknown) => void }) {
  const [text, setText] = useState(want.value ?? ''), [sending, setSending] = useState(false), first = useRef<HTMLButtonElement>(null)
  const answer = (a: boolean | string) => api('/page', 'POST', { answer: a }).catch(fail)
  useEffect(() => first.current?.focus(), [])
  const give = async (files: FileList | null) => {
    if (!files?.length) return
    setSending(true)
    try {
      for (let i = 0; i < files.length; i++) {
        const r = await fetch('/api/files', { method: 'POST', headers: { 'x-name': encodeURIComponent(files[i].name), 'x-left': String(files.length - 1 - i) }, body: files[i] })
        if (!r.ok) throw new Error((await r.json()).error)
      }
    } catch (e) { setSending(false); fail(e) }
  }
  return <div className="wants" role="alertdialog" aria-label={want.kind === 'file' ? 'The page wants a file' : 'The page asks'}>
    {want.kind === 'file' ? <><b>{want.many ? 'Which files should the page get?' : 'Which file should the page get?'}</b>
      <label className="btn main">{sending ? 'Giving it to the page…' : 'Choose from this computer'}<input type="file" multiple={want.many} disabled={sending} onChange={e => give(e.target.files)} /></label>
      <button ref={first} className="btn" disabled={sending} onClick={() => answer(false)}>Cancel</button></>
      : <form onSubmit={e => { e.preventDefault(); answer(want.kind === 'prompt' ? text : true) }}><b>The page asks</b><p>{want.text}</p>{want.kind === 'prompt' && <input value={text} onChange={e => setText(e.target.value)} aria-label="Your answer" />}
        <button ref={first} className="btn main">OK</button><button type="button" className="btn" onClick={() => answer(false)}>Cancel</button></form>}</div>
}

export function Live({ st, steps, point, close, fail }: { st: State; steps: Step[]; point: Point | null; close: () => void; fail: (e: unknown) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null), ws = useRef<WebSocket | null>(null), last = useRef(0)
  const [seen, setSeen] = useState(false), [addr, setAddr] = useState('')
  const mine = st.control === 'user', on = st.browser || !!st.run, working = st.run?.status === 'running'
  useEffect(() => {
    if (!on) { setSeen(false); return }
    let stop = false, timer = 0
    const connect = () => {
      const s = (ws.current = new WebSocket(`ws://${location.host}/live`))
      s.binaryType = 'blob'
      s.onmessage = async e => {
        const pic = await createImageBitmap(e.data as Blob), c = canvas.current
        if (!c) return
        if (c.width !== pic.width || c.height !== pic.height) { c.width = pic.width; c.height = pic.height }
        c.getContext('2d')!.drawImage(pic, 0, 0)
        pic.close()
        setSeen(true)
      }
      s.onclose = () => { if (!stop) timer = window.setTimeout(connect, 1500) }
    }
    connect()
    return () => { stop = true; clearTimeout(timer); ws.current?.close() }
  }, [on])
  const tell = (m: object) => { if (mine && ws.current?.readyState === 1) ws.current.send(JSON.stringify(m)) }
  const at = (e: { clientX: number; clientY: number }) => { const r = canvas.current!.getBoundingClientRect(); return { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height } }
  useEffect(() => {  // React's wheel listener can't stop the page from scrolling
    const c = canvas.current
    if (!c || !mine) return
    const f = (e: WheelEvent) => { e.preventDefault(); tell({ t: 'wheel', dx: e.deltaX, dy: e.deltaY, ...at(e) }) }
    c.addEventListener('wheel', f, { passive: false })
    c.focus()
    return () => c.removeEventListener('wheel', f)
  }, [mine, seen])
  const control = (to: string) => api('/control', 'POST', { to }).catch(fail)
  const stops = stopsOf(steps), site = stops[stops.length - 1] ?? ''
  const did = [...steps].reverse().find(s => s.kind === 'act'), [label, tone] = st.run?.id ? SAY[st.run.status] ?? [st.run.status, 'go'] : mine ? SAY.yours : ['Browser', '']
  return (
    <aside className={`live ${tone}`} style={line(site)} aria-label="The browser">
      <header>
        <span className="state"><i /><b>{label}</b>{did && working && <span className="caption">{say(did)}</span>}</span>
        {mine ? <button className="btn main" onClick={() => control('agent')}><Play size={13} fill="currentColor" />{st.run?.id ? 'Hand back' : 'Done'}</button>
          : <button className="btn" onClick={() => control('user')}><Hand size={14} />{st.run?.id ? 'Take over' : on ? 'Use it myself' : 'Open browser'}</button>}
        <button className="icon" aria-label="Hide the browser" title="Hide" onClick={close}><X size={17} /></button>
      </header>
      <div className="glass">
        {mine ? <form className="addr" onSubmit={e => { e.preventDefault(); tell({ t: 'open', url: addr }) }}>
          <button type="button" className="icon" aria-label="Back" onClick={() => tell({ t: 'back' })}><ArrowLeft size={15} /></button>
          <button type="button" className="icon" aria-label="Reload" onClick={() => tell({ t: 'reload' })}><RotateCw size={14} /></button>
          <input value={addr} onChange={e => setAddr(e.target.value)} placeholder="Type an address and press Enter" aria-label="Address" spellCheck={false} /></form>
          : <div className="addr">{site && <><Bullet site={site} size={18} /><span>{site}</span></>}</div>}
        <div className="view">
          <canvas ref={canvas} width={1280} height={800} tabIndex={mine ? 0 : -1} hidden={!seen || !on} aria-label={mine ? 'Live view of the browser. Your keys go to the page. Press F6 to leave it.' : 'Live view of the browser'} title={mine ? 'F6 leaves the page' : undefined}
            onContextMenu={e => e.preventDefault()} onPaste={e => { e.preventDefault(); tell({ t: 'text', text: e.clipboardData.getData('text/plain') }) }}
            onPointerDown={e => { if (mine && e.button === 0) { e.currentTarget.focus(); e.currentTarget.setPointerCapture(e.pointerId); tell({ t: 'down', n: e.detail || 1, ...at(e) }) } }}
            onPointerUp={e => { if (e.button === 0) tell({ t: 'up', n: e.detail || 1, ...at(e) }) }}
            onPointerMove={e => { if (mine && Date.now() - last.current > 40) { last.current = Date.now(); tell({ t: 'move', ...at(e) }) } }}
            onKeyDown={e => {
              if (!mine) return
              if (e.key === 'F6') { e.preventDefault(); return e.currentTarget.closest('.live')?.querySelector<HTMLElement>('header .btn')?.focus() }  // every other key goes to the page, so this is the way out
              const ctrl = e.ctrlKey || e.metaKey
              if (ctrl && e.key.toLowerCase() === 'v') return
              if (KEYS.has(e.key) || (ctrl && /^[acxzy]$/i.test(e.key))) { e.preventDefault(); tell({ t: 'key', key: e.key.length === 1 ? e.key.toLowerCase() : e.key, ctrl, shift: e.shiftKey }) }
              else if (e.key.length === 1 && !ctrl) { e.preventDefault(); tell({ t: 'text', text: e.key }) }
            }} />
          {seen && on && !mine && st.run && point && <div className="pointer" style={{ left: `${point.x * 100}%`, top: `${point.y * 100}%` }} aria-hidden="true">
            <i key={point.n} /><svg viewBox="0 0 24 24" width="22" height="22"><path d="M4 2.5 20 11l-7 2.2L9.7 20z" /></svg></div>}
          {st.want && <Wants want={st.want} fail={fail} key={st.want.kind + st.want.text} />}
          {(!seen || !on) && <div className="off">{on ? <><i className="spin" /><p>Waiting for the first picture…</p></>
            : <><i className="badge"><KeyRound size={18} /></i><p><b>Sign in to your sites here</b>Open the browser and log in to the shops and services you use. For Google, use Settings, Accounts and logins.</p></>}</div>}
        </div>
      </div>
      {mine && <input className="type" placeholder="On a phone? Type here, then press Enter" aria-label="Type into the page" onKeyDown={e => {
        if (e.key === 'Enter') { const t = e.currentTarget.value; tell(t ? { t: 'text', text: t } : { t: 'key', key: 'Enter' }); e.currentTarget.value = '' } }} />}
      {stops.length > 0 && <div className="route">
        <ol className="line-map" aria-label="Sites on this trip">{stops.slice(-5).map((s, i, a) => <li key={i + s} style={line(s)} className={i === a.length - 1 ? 'here' : ''}><Bullet site={s} size={26} /><span>{s}</span></li>)}</ol>
      </div>}
    </aside>)
}
