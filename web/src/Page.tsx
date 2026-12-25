import { ChevronLeft, ChevronRight, Check, Copy, Pencil, Quote, Undo2, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { api, type Message } from './api'
import { linked } from './bits'
import { print, Text } from './ChatView'
import { SaveAs } from './Files'

/** From this length on, an answer is easier to read as a page of its own. */
export const LONG = 900
const answers = (msgs: Message[], also: number[]) => msgs.filter(m => m.role === 'assistant' && !m.meta.error && !m.meta.quiz && (m.content.length >= LONG || also.includes(m.id)))
const plain = (s: string) => s.replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/[*_`#]/g, '').trim()
/** The headings of the text, but not a "# comment" inside a piece of code. */
export const headings = (s: string) => s.replace(/^(```|~~~)[\s\S]*?^\1/gm, '').split('\n').map(l => /^#{1,4}\s+(.+)$/.exec(l)?.[1]).filter((x): x is string => !!x).map(plain)

/** A long answer beside the chat: to read, to change by a word in the chat, to ask about one passage, and to keep. */
export function Page({ msgs, id, show, close, send, about, busy }: { msgs: Message[]; id: number; show: (id: number) => void; close: () => void; send: (t: string) => Promise<void>; about: (passage: string) => void; busy: boolean }) {
  const [also, setAlso] = useState<number[]>([id]), [copied, setCopied] = useState(false), [asked, setAsked] = useState(0), [mark, setMark] = useState<{ text: string; x: number; y: number } | null>(null)
  const [draft, setDraft] = useState<string | null>(null), [bad, setBad] = useState(''), pen = useRef<HTMLButtonElement>(null)
  const body = useRef<HTMLElement>(null), pages = answers(msgs, also), at = pages.findIndex(m => m.id === id), m = pages[at], newest = msgs[msgs.length - 1]
  const heads = useMemo(() => headings(m?.content ?? ''), [m?.content])
  const seen = useRef(newest?.id ?? 0)
  useEffect(() => {  // what was asked for from here, or a new long answer, takes the place of the old one. The old one stays one press away
    if (!newest || newest.id <= seen.current || draft != null) return  // never away from what is being typed
    seen.current = newest.id
    if (newest.role !== 'assistant') return
    if (asked && !newest.meta.error) { setAlso(x => [...x, newest.id]); show(newest.id) } else if (newest.content.length >= LONG && !newest.meta.error) show(newest.id)
    setAsked(0)
  }, [newest?.id, draft == null])
  useEffect(() => { body.current?.parentElement?.scrollTo(0, 0); setMark(null); setDraft(null); setBad('') }, [id])
  useEffect(() => { if (at < 0) close() }, [at])
  if (!m) return null
  const before = msgs.filter(q => q.role === 'user' && q.id < m.id).pop()?.content ?? '', title = (heads[0] || plain(before.split('\n')[0]) || 'Page').slice(0, 90)
  const change = (t: string) => { setAsked(1); send(t).catch(() => setAsked(0)) }
  const keep = (b: object) => api(`/messages/${m.id}`, 'PUT', b).then(() => { setDraft(null); setBad(''); setTimeout(() => pen.current?.focus()) }).catch(e => setBad(e.message))
  const save = () => { if (draft === m.content) setDraft(null); else keep({ content: draft }) }
  const pick = () => setTimeout(() => {
    const s = getSelection(), text = s?.toString().replace(/\s+/g, ' ').trim() ?? '', box = body.current?.parentElement
    if (!s?.rangeCount || !box || text.length < 3 || !body.current!.contains(s.anchorNode) || !body.current!.contains(s.focusNode)) return setMark(null)
    const r = s.getRangeAt(0).getBoundingClientRect(), b = box.getBoundingClientRect()
    setMark({ text: text.slice(0, 400), x: Math.min(Math.max(r.left + r.width / 2 - b.left, 80), b.width - 80), y: Math.max(r.top - b.top + box.scrollTop - 46, box.scrollTop + 4) })
  })
  return (
    <aside className="sheet" aria-label={`Page: ${title}`} onKeyDown={e => { if (e.key === 'Escape') { if (draft == null) close(); else if (draft === m.content) setDraft(null) } }}>
      <header><b title={title}>{title}</b>
        {pages.length > 1 && draft == null && <span className="turnover"><button className="icon" aria-label="The page before" disabled={at < 1} onClick={() => show(pages[at - 1].id)}><ChevronLeft size={17} /></button><small>{at + 1} of {pages.length}</small><button className="icon" aria-label="The next page" disabled={at >= pages.length - 1} onClick={() => show(pages[at + 1].id)}><ChevronRight size={17} /></button></span>}
        <button className="icon" aria-label="Copy the page" title="Copy" onClick={() => navigator.clipboard.writeText(m.content).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1600) }).catch(() => {})}>{copied ? <Check size={16} /> : <Copy size={16} />}</button>
        {!m.meta.quiz && !busy && draft == null && <button className="icon" ref={pen} aria-label="Change the page yourself" title="Edit" onClick={() => { setMark(null); setDraft(m.content) }}><Pencil size={16} /></button>}
        <SaveAs m={m} size={16} print={() => { if (body.current) print(body.current) }} />
        <button className="icon" aria-label="Close the page" title="Close" onClick={close}><X size={18} /></button></header>
      {draft != null ? <div className="leaf pen"><textarea autoFocus aria-label="The text of the page" aria-describedby="how-to-write" spellCheck value={draft} onChange={e => setDraft(e.target.value)} onFocus={e => { e.target.setSelectionRange(0, 0); e.target.scrollTop = 0 }}
        onKeyDown={e => { if ((e.ctrlKey || e.metaKey) && (e.key === 'Enter' || e.key.toLowerCase() === 's')) { e.preventDefault(); save() } }} /></div> : <div className="leaf" onMouseUp={pick} onKeyUp={pick}>
        {heads.length > 2 && <nav aria-label="On this page"><ol>{heads.map((h, i) => <li key={i}><button onClick={() => body.current?.querySelectorAll('h1,h2,h3,h4')[i]?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' })}>{h}</button></li>)}</ol></nav>}
        <article className="assistant" ref={body}><Text>{linked(m.content, m.meta.links, m.meta.sources)}</Text></article>
        {mark && <button className="btn main passage" style={{ left: mark.x, top: mark.y }} onMouseDown={e => e.preventDefault()} onClick={() => { about(mark.text); setMark(null); getSelection()?.removeAllRanges() }}><Quote size={14} />Ask about this</button>}
      </div>}
      <footer>{draft != null ? <><button className="btn main" onClick={save}>Save</button><button className="btn" onClick={() => { setDraft(null); setBad('') }}>Cancel</button><span id="how-to-write" role={bad ? 'alert' : undefined}>{bad || '# makes a heading, - a point, **two stars** bold'}</span></> : busy ? <span role="status">{asked ? 'Writing the new version…' : 'Errand is working…'}</span> : <>{([['Shorter', 'Make it shorter'], ['Simpler words', 'Say it in simpler words'], ['More detail', 'Add more detail']] as const).map(([l, t]) => <button key={l} className="chip" onClick={() => change(t)}>{l}</button>)}{m.meta.first != null && <button className="chip" onClick={() => keep({ first: true })}><Undo2 size={14} />Undo my changes</button>}{bad && <span role="alert">{bad}</span>}</>}</footer>
    </aside>)
}
