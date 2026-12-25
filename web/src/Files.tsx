import { CalendarPlus, Download, Eye, FileDown, FileSpreadsheet, FileText, Image as Picture, Paperclip, Presentation, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, pickFor, type Message, type State } from './api'
import { Look } from './Look'

export type Attached = { id: number; name: string; kind: string; src?: string }

/** Photos are made smaller here, so that they reach the model quickly. Every kind the browser can show becomes a JPEG. */
async function shrink(f: File): Promise<Blob> {
  const url = URL.createObjectURL(f), img = new Image()
  try {
    img.src = url
    await img.decode()
    const k = Math.min(1, 1600 / Math.max(img.naturalWidth, img.naturalHeight)), c = document.createElement('canvas')
    c.width = Math.max(1, Math.round(img.naturalWidth * k)); c.height = Math.max(1, Math.round(img.naturalHeight * k))
    const g = c.getContext('2d')!
    g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height)
    return await new Promise((ok, no) => c.toBlob(b => (b ? ok(b) : no(new Error())), 'image/jpeg', 0.88))
  } catch { throw new Error(`I can’t open ${f.name}. Save it as JPG or PNG, then try again.`) } finally { URL.revokeObjectURL(url) }
}

export async function upload(f: File): Promise<Attached> {
  const picture = f.type.startsWith('image/') || /\.(heic|heif)$/i.test(f.name), body = picture ? await shrink(f) : f
  const name = picture ? (f.name || 'photo').replace(/\.\w+$/, '') + '.jpg' : f.name
  let r: Response
  try { r = await fetch('/api/attach', { method: 'POST', headers: { 'x-name': encodeURIComponent(name) }, body }) } catch { throw new Error('Errand does not answer. Is it still running?') }
  const d = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(d.error || `That file did not arrive (${r.status}).`)
  return d
}

const icon = (k: string) => (k === 'sheet' ? <FileSpreadsheet size={16} /> : k === 'picture' ? <Picture size={16} /> : <FileText size={16} />)

export const Chip = ({ f, drop }: { f: Attached; drop?: () => void }) => (
  <span className={'file' + (f.kind === 'picture' ? ' pic' : '')}>{f.kind === 'picture' ? <img src={`/api/attach/${f.id}`} alt={f.name} /> : <>{icon(f.kind)}<span>{f.name}</span></>}
    {drop && <button type="button" aria-label={`Remove ${f.name}`} title="Remove" onClick={drop}><X size={13} /></button>}</span>)

const KIND: Record<string, [string, typeof FileText]> = { docx: ['Word', FileText], xlsx: ['Excel', FileSpreadsheet], pptx: ['PowerPoint', Presentation], csv: ['CSV', FileSpreadsheet], md: ['Text', FileText], ics: ['Calendar', CalendarPlus] }
const TABLE = /^.*\|.*\n\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/m

/** A file that Errand made: one press saves it, and another shows what is in it. */
export function Made({ m }: { m: Message }) {
  const f = m.meta.file!, [name, Icon] = KIND[f.kind] ?? KIND.md
  const [open, setOpen] = useState(false), id = f.of ?? m.id
  return <><a className={'ready ' + f.kind} href={`/api/files/${f.of ?? m.id}/${f.kind}`} download={f.name}><span className="sort"><Icon size={20} /></span><span><b>{f.name.replace(/\.\w+$/, '')}</b><small>{name} file</small></span><span className="btn main"><Download size={15} />Download</span></a>
    {['docx', 'xlsx', 'csv'].includes(f.kind) && <><button className="pill peek" aria-expanded={open} onClick={() => setOpen(!open)}><Eye size={14} />{open ? 'Close the preview' : 'Look inside'}</button>{open && <Look id={id} kind={f.kind} name={f.name} />}</>}</>
}

/** Every answer can be kept as a file: the kinds that suit it. */
export function SaveAs({ m, print, size = 15 }: { m: Message; print: () => void; size?: number }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    if (!open) return
    box.current?.querySelector<HTMLElement>('.sheetlist a, .sheetlist button')?.focus()
    const away = (e: Event) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('pointerdown', away); document.addEventListener('focusin', away)
    return () => { document.removeEventListener('pointerdown', away); document.removeEventListener('focusin', away) }
  }, [open])
  const kinds = ['docx', ...(TABLE.test(m.content) ? ['xlsx', 'csv'] : []), 'pptx', 'md']
  return <span className="saveas" ref={box} onKeyDown={e => { if (e.key === 'Escape' && open) { e.stopPropagation(); setOpen(false); box.current?.querySelector('button')?.focus() } }}>
    <button className="icon" aria-label="Save as a file" title="Save as a file" aria-expanded={open} onClick={() => setOpen(!open)}><FileDown size={size} /></button>
    {open && <span className="sheetlist" role="group" aria-label="Save as">
      <button onClick={() => { setOpen(false); print() }}><FileDown size={15} />PDF or print</button>
      {kinds.map(k => { const [name, Icon] = KIND[k]; return <a key={k} href={`/api/files/${m.id}/${k}`} download onClick={() => setTimeout(() => setOpen(false))}><Icon size={15} />{name}</a> })}</span>}</span>
}

/** Says before sending who gets to see the file. */
export function Goes({ st, files }: { st: State; files: Attached[] }) {
  const p = pickFor(st.settings, files.some(f => ['picture', 'scan'].includes(f.kind)) ? 'vision' : 'chat'), who = st.providers.find(x => x.id === p.provider)
  return <small className="goes">{!who || who.local ? 'Read on this computer. It goes nowhere else.' : `When you send this, ${who.label} gets it, because its model answers.`}</small>
}

/** Files found on this computer. Pressing one puts a copy beside the next message. */
export function Found({ id, rows }: { id: number; rows: { name: string; size: number }[] }) {
  const [state, setState] = useState<Record<number, string>>({})
  const take = (n: number) => { setState(s => ({ ...s, [n]: '…' })); api<Attached>(`/found/${id}`, 'POST', { n }).then(f => { dispatchEvent(new CustomEvent('errand-file', { detail: f })); setState(s => ({ ...s, [n]: '' })) }).catch(e => setState(s => ({ ...s, [n]: e.message }))) }
  return <div className="found"><p>Ask about one of them:</p><div className="chips">{rows.slice(0, 6).map((r, n) => <button key={n} className="chip" disabled={state[n] === '…'} onClick={() => take(n)}><Paperclip size={14} />{r.name}</button>)}</div>
    <div role="alert">{Object.values(state).filter(x => x && x !== '…').slice(-1)}</div></div>
}
