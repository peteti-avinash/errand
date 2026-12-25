import { ArrowRight, Check, RotateCcw, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api } from './api'

type Item = { q: string; options: string[]; right: number; why: string }
export type QuizData = { title: string; items: Item[]; given?: (number | null)[] }

/** A quiz inside the chat: one question at a time, the answer at once, and the wrong ones again at the end. */
export function QuizCard({ id, quiz, say }: { id: number; quiz: QuizData; say: (t: string) => void }) {
  const n = quiz.items.length, [given, setGiven] = useState<(number | null)[]>(() => quiz.items.map((_, i) => quiz.given?.[i] ?? null))
  const [only, setOnly] = useState<number[]>(() => quiz.items.map((_, i) => i)), [at, setAt] = useState(() => Math.max(0, quiz.items.findIndex((_, i) => quiz.given?.[i] == null)))
  const [over, setOver] = useState(() => !!quiz.given && quiz.given.length === n && quiz.given.every(g => g != null)), box = useRef<HTMLElement>(null), moved = useRef(false)
  const i = only[at], x = quiz.items[i], mine = given[i], right = given.filter((g, k) => g === quiz.items[k].right).length, wrong = quiz.items.map((_, k) => k).filter(k => given[k] !== quiz.items[k].right)
  useEffect(() => { if (moved.current) box.current?.querySelector<HTMLElement>('h4')?.focus() }, [at, over, only])
  const answer = (o: number) => { if (mine != null) return; const g = given.map((v, k) => (k === i ? o : v)); setGiven(g); api(`/quiz/${id}`, 'POST', { given: g }).catch(() => {}) }
  const next = () => { moved.current = true; if (at + 1 < only.length) setAt(at + 1); else setOver(true) }
  const again = (which: number[]) => { moved.current = true; setGiven(g => g.map((v, k) => (which.includes(k) ? null : v))); setOnly(which); setAt(0); setOver(false) }
  return <section className="quiz" ref={box} aria-label={`Quiz: ${quiz.title}`} onKeyDown={e => { const k = '1234'.indexOf(e.key); if (!over && k >= 0 && !e.ctrlKey && !e.metaKey && !e.altKey) answer(k) }}>
    <header><b>{quiz.title}</b><small>{over ? `${right} of ${n} right` : `Question ${at + 1} of ${only.length}`}</small></header>
    <div className="gone-by" aria-hidden="true"><i style={{ width: `${over ? 100 : (at + (mine != null ? 1 : 0)) / only.length * 100}%` }} /></div>
    {over ? <div className="end"><h4 tabIndex={-1}>{right === n ? 'All of them right!' : right >= n * .7 ? 'Well done.' : right >= n * .4 ? 'A good start.' : 'Now you know what to read again.'}</h4>
      {!!wrong.length && <ul>{wrong.map(k => <li key={k}><span>{quiz.items[k].q}</span><b>{quiz.items[k].options[quiz.items[k].right]}</b></li>)}</ul>}
      <p className="go">{!!wrong.length && <button className="btn main" onClick={() => again(wrong)}><RotateCcw size={15} />Only the wrong ones</button>}<button className="btn" onClick={() => again(quiz.items.map((_, k) => k))}>From the start</button>
        <button className="btn" onClick={() => say(`Quiz me on ${quiz.title} with harder questions`)}>Harder questions</button></p></div>
      : <><h4 tabIndex={-1}>{x.q}</h4>
        <div className="options" role="group" aria-label="Options">{x.options.map((o, k) => <button key={k} disabled={mine != null} className={mine == null ? '' : k === x.right ? 'yes' : k === mine ? 'no' : 'rest'} onClick={() => answer(k)}><kbd>{k + 1}</kbd><span>{o}</span>{mine != null && k === x.right && <Check size={17} aria-label="Right" />}{mine === k && k !== x.right && <X size={17} aria-label="Wrong" />}</button>)}</div>
        <div role="status">{mine != null && <p className="why"><b>{mine === x.right ? 'Right.' : 'Not quite.'}</b> {x.why}</p>}</div>
        {mine != null && <p className="go"><button className="btn main" autoFocus onClick={next}>{at + 1 < only.length ? 'Next question' : 'See the result'}<ArrowRight size={15} /></button></p>}</>}
  </section>
}
