import { Check, RotateCcw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api } from './api'

type Card = { id: number; front: string; back: string }
export type FlashData = { title: string; items: Card[] }

/** Flashcards inside the chat. A card that was not known comes again at the end of the round. The program decides on which day each one comes back. */
export function FlashCards({ flash }: { flash: FlashData }) {
  const [queue, setQueue] = useState(flash.items), [at, setAt] = useState(0), [open, setOpen] = useState(false), [next, setNext] = useState<Record<number, string>>({}), [bad, setBad] = useState('')
  const box = useRef<HTMLElement>(null), moved = useRef(false), c = queue[at], n = flash.items.length, known = new Set(queue.slice(0, at).filter((x, i) => !queue.slice(i + 1).some(y => y.id === x.id)).map(x => x.id)).size
  useEffect(() => { if (moved.current) box.current?.querySelector<HTMLElement>('.face')?.focus() }, [at, open])
  const show = () => { moved.current = true; setOpen(true) }
  const answer = (knew: boolean) => {
    if (!open || !c) return
    api<{ next: string }>(`/flash/${c.id}`, 'POST', { knew }).then(r => { setBad(''); setNext(x => ({ ...x, [c.id]: r.next })) }).catch(e => setBad(e.message))
    if (!knew) setQueue(q => [...q, c])
    moved.current = true; setOpen(false); setAt(at + 1)
  }
  const again = () => { moved.current = true; setQueue(flash.items); setAt(0); setOpen(false) }
  const days = Object.entries(Object.values(next).reduce<Record<string, number>>((a, d) => ({ ...a, [d]: (a[d] ?? 0) + 1 }), {}))
  return <section className="quiz flash" ref={box} aria-label={`Flashcards: ${flash.title}`} onKeyDown={e => { if (e.ctrlKey || e.metaKey || e.altKey || !open) return; if (e.key === '1') answer(false); if (e.key === '2') answer(true) }}>
    <header><b>{flash.title}</b><small>{c ? `${known} of ${n} known` : `${n} card${n === 1 ? '' : 's'}`}</small></header>
    <div className="gone-by" aria-hidden="true"><i style={{ width: `${(c ? known / n : 1) * 100}%` }} /></div>
    {c ? <>
      <button className={'face' + (open ? ' open' : '')} onClick={() => (open ? undefined : show())} aria-expanded={open}><span>{c.front}</span>{open ? <b aria-live="polite">{c.back}</b> : <small>Think of the answer, then press</small>}</button>
      <p className="go">{open ? <><button key="no" className="btn" onClick={() => answer(false)}><kbd>1</kbd>Not yet</button><button key="yes" className="btn main" onClick={() => answer(true)}><kbd>2</kbd>I knew it</button></> : <button key="show" className="btn main" onClick={show}>Show the answer</button>}</p></>
      : <div className="end"><h4 tabIndex={-1} className="face-end"><Check size={18} />Done for now.</h4>
        {!!days.length && <p>They come back: {days.map(([d, k]) => `${k} ${d}`).join(', ')}.</p>}
        <p className="go"><button className="btn" onClick={again}><RotateCcw size={15} />Once more</button></p></div>}
    <div role="alert">{bad}</div>
  </section>
}
