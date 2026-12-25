import { Blocks, Check, Code, Play, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from './api'
import { Sure } from './bits'
import type { Fail } from './Pages'

export type Feature = { id: number; title: string; what: string; phrases: string[]; examples: { say: string; said: string }[]; code: string; status: 'draft' | 'on' | 'off'; used: number }

/** What a feature does, its program and a place to try it. Nothing here switches it on without a press. */
function Body({ f, fail, load }: { f: Feature; fail: Fail; load: () => void }) {
  const [code, setCode] = useState(false), [text, setText] = useState(f.examples[0]?.say ?? ''), [said, setSaid] = useState('')
  const act = (what: string) => api(`/features/${f.id}`, 'POST', { do: what }).then(load).catch(fail)
  return <>
    <form className="tryit" onSubmit={e => { e.preventDefault(); setSaid('…'); api<{ said: string }>(`/features/${f.id}`, 'POST', { do: 'try', text }).then(r => setSaid(r.said)).catch(x => { setSaid(''); fail(x) }) }}>
      <input value={text} onChange={e => setText(e.target.value)} aria-label={`Try ${f.title}`} /><button className="btn" disabled={!text.trim()}><Play size={14} />Try</button></form>
    {said && <p className="said" role="status">{said}</p>}
    {code && <pre className="code" tabIndex={0}><code>{f.code}</code></pre>}
    <footer>
      {f.status !== 'on' ? <button className="btn main" onClick={() => act('on')}><Check size={15} />{f.status === 'draft' ? 'Add it' : 'Switch on'}</button> : <button className="btn" onClick={() => act('off')}>Switch off</button>}
      <button className="btn quiet" aria-expanded={code} onClick={() => setCode(!code)}><Code size={15} />{code ? 'Hide the program' : 'Show the program'}</button>
      <Sure className="btn quiet" label={`Delete ${f.title}`} onYes={() => act('delete')}><Trash2 size={14} />Delete</Sure></footer></>
}

export function FeatureCard({ id, beat, fail }: { id: number; beat: number; fail: Fail }) {
  const [f, setF] = useState<Feature | null>(null)
  const load = () => { api<Feature[]>('/features').then(a => setF(a.find(x => x.id === id) ?? null)).catch(fail) }
  useEffect(load, [id, beat])
  return f && <div className="feature" role="group" aria-label={f.title}><p className="state"><Blocks size={16} />{f.status === 'on' ? 'In use' : f.status === 'off' ? 'Switched off' : 'Not in use yet'}</p><Body f={f} fail={fail} load={load} /></div>
}

export function FeatureList({ beat, fail, ask }: { beat: number; fail: Fail; ask: (t: string) => void }) {
  const [all, setAll] = useState<Feature[]>([]), [wish, setWish] = useState('')
  const load = () => { api<Feature[]>('/features').then(setAll).catch(fail) }
  useEffect(load, [beat])
  return <><h2>Features I write myself</h2><p className="hint">Tell me what is missing. I write a small program for it, test it in a locked box without internet or your files, and show you the results. You decide whether it is used.</p>
    <form className="tryit" onSubmit={e => { e.preventDefault(); ask(`Build a feature that does this: ${wish.trim()}`) }}><input value={wish} onChange={e => setWish(e.target.value)} placeholder="Split a bill between friends, with a tip" aria-label="What should I be able to do?" /><button className="btn main" disabled={wish.trim().length < 6}>Build it</button></form>
    {all.map(f => <section className="card feature" key={f.id}><p className="state"><Blocks size={16} />{f.status === 'on' ? (f.used ? `In use, ${f.used} time${f.used === 1 ? '' : 's'} so far` : 'In use') : f.status === 'off' ? 'Switched off' : 'Not in use yet'}</p><h3>{f.title}</h3><p>{f.what}</p><Body f={f} fail={fail} load={load} /></section>)}</>
}
