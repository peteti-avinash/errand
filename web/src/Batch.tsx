import { Check, Clock, Hand, LoaderCircle, Square, TriangleAlert } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api } from './api'

type Row = { chat: number; text: string; state: 'waiting' | 'working' | 'asks' | 'done' | 'failed' | 'gone'; now: string; gist: string }
const ICON = { waiting: Clock, working: LoaderCircle, asks: Hand, done: Check, failed: TriangleAlert, gone: TriangleAlert }
const SAID = { waiting: 'Waiting for its turn', working: 'Working', asks: 'Needs you', done: 'Done', failed: 'Not finished', gone: 'Deleted' }

/** Several things handed over in one message: what each of them is doing right now. */
export function BatchCard({ id, open, fail }: { id: number; open: (chat: number) => void; fail: (e: unknown) => void }) {
  const [rows, setRows] = useState<Row[] | null>(null), busy = useRef(true)
  const at = (r: Row) => ['waiting', 'working', 'asks'].includes(r.state)
  const load = () => { api<Row[]>(`/batch/${id}`).then(x => { busy.current = x.some(at); setRows(x) }).catch(() => { busy.current = false }) }
  useEffect(() => { load(); const t = setInterval(() => { if (busy.current) load() }, 1200); return () => clearInterval(t) }, [id])
  if (!rows) return null
  const done = rows.filter(r => !at(r)).length
  return <section className="batch" aria-label={`${done} of ${rows.length} done`}>
    <div className="gone-by" aria-hidden="true"><i style={{ width: `${done / rows.length * 100}%` }} /></div>
    <ol>{rows.map(r => { const Icon = ICON[r.state]; return <li key={r.chat} className={r.state}>
      <button onClick={() => r.state !== 'gone' && open(r.chat)} disabled={r.state === 'gone'}><span className="lamp" title={SAID[r.state]}><Icon size={16} /></span>
        <span><b>{r.text}</b><small>{r.gist && !at(r) ? r.gist.replace(/\*\*/g, '') : at(r) && r.now ? r.now : SAID[r.state]}</small></span></button></li> })}</ol>
    <footer><span role="status">{done === rows.length ? 'All done' : `${done} of ${rows.length} done`}</span>
      {done < rows.length && <button className="btn quiet" onClick={() => Promise.all(rows.filter(at).map(r => api(`/stop/${r.chat}`, 'POST'))).then(load).catch(fail)}><Square size={13} />Stop all</button>}</footer>
  </section>
}
