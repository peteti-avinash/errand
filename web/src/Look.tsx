import { useEffect, useState } from 'react'
import { api } from './api'
import { Graph, Words, type Graph as Drawn, type Span } from './Slides'

type Part = { k: 'title' | 'h' | 'p' | 'li' | 'quote' | 'code' | 'hr' | 'table' | 'chart'; n?: number; d?: number; t?: Span[]; rows?: Span[][][]; chart?: Drawn }
type Sheet = { name: string; head: boolean; rows: [string, boolean][][]; more: number }
type Inside = { parts?: Part[]; sheets?: Sheet[]; more?: number }

const column = (n: number): string => (n < 26 ? '' : column(Math.floor(n / 26) - 1)) + String.fromCharCode(65 + n % 26)

function Piece({ p }: { p: Part }) {
  const t = p.t ?? []
  if (p.k === 'title') return <h3 className="t"><Words t={t} /></h3>
  if (p.k === 'h') return <h4 className={'h' + p.n}><Words t={t} /></h4>
  if (p.k === 'li') return <p className="item" style={{ marginLeft: 22 + (p.d ?? 0) * 22 }}><span>{p.n ? `${p.n}.` : '•'}</span><Words t={t} /></p>
  if (p.k === 'hr') return <hr />
  if (p.k === 'code') return <pre>{t[0]?.[0]}</pre>
  if (p.k === 'quote') return <blockquote><Words t={t} /></blockquote>
  if (p.k === 'chart') return <figure>{p.chart!.what && <figcaption>{p.chart!.what}</figcaption>}<Graph g={p.chart!} high={320} /></figure>
  if (p.k === 'table') return <div className="wide"><table><tbody>{p.rows!.map((r, i) => <tr key={i}>{r.map((c, k) => (i ? <td key={k}><Words t={c} /></td> : <th key={k} scope="col"><Words t={c} /></th>))}</tr>)}</tbody></table></div>
  return <p><Words t={t} /></p>
}

/** What a Word or Excel file holds, before it is saved. */
export function Look({ id, kind, name }: { id: number; kind: string; name: string }) {
  const [d, setD] = useState<Inside | null>(null), [bad, setBad] = useState(''), [at, setAt] = useState(0)
  useEffect(() => { api<Inside>(`/look/${id}/${kind}`).then(setD).catch(e => setBad(e.message)) }, [id, kind])
  if (bad) return <p className="about" role="alert">{bad}</p>
  if (!d) return <p className="about" role="status">Opening…</p>
  const s = d.sheets?.[at]
  if (!s) return <section className="leafof" aria-label={`Preview of ${name}`} tabIndex={0}>{d.parts?.map((p, i) => <Piece key={i} p={p} />)}{!!d.more && <p className="rest">The file goes on after this.</p>}</section>
  const wide = Math.max(...s.rows.map(r => r.length))
  return <section className="cells" aria-label={`Preview of ${name}`}>
    <div className="wide" tabIndex={0} role="group" aria-label={`Sheet ${s.name}`}><table><thead><tr><th aria-hidden="true" />{Array.from({ length: wide }, (_, k) => <th key={k} scope="col">{column(k)}</th>)}</tr></thead>
      <tbody>{s.rows.map((r, i) => <tr key={i} className={s.head && !i ? 'heads' : undefined}><th scope="row">{i + 1}</th>{Array.from({ length: wide }, (_, k) => <td key={k} className={r[k]?.[1] ? 'n' : undefined}>{r[k]?.[0]}</td>)}</tr>)}</tbody></table></div>
    {s.more > 0 && <p className="rest">{s.more} more {s.more === 1 ? 'row is' : 'rows are'} in the file.</p>}
    {d.sheets!.length > 1 && <div className="tabs" role="group" aria-label="Sheets">{d.sheets!.map((x, i) => <button key={i} aria-pressed={i === at} onClick={() => setAt(i)}>{x.name}</button>)}</div>}
  </section>
}
