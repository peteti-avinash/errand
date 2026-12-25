import { ChevronLeft, ChevronRight, Maximize } from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { api } from './api'

export type Span = [string, string]
type Series = { name: string; values: number[]; shown: string[] }
export type Graph = { shape: 'line' | 'columns' | 'bars'; what: string; says: string; names: string[]; series: Series[] }
type Page = { title: string; first: boolean; big: number; size: number; lines: { d: number; m: string; t: Span[] }[]; rows: Span[][][] | null; small: number; note: Span[]; chart: Graph | null }

// a slide is 960 points wide, and the card on the screen is 100cqw wide: everything grows and shrinks with it
const pt = (n: number) => `${n / 9.6}cqw`
export const Words = ({ t }: { t: Span[] }) => <>{t.map(([s, how], i) => { const w = how.includes('i') ? <i>{s}</i> : s; return how.includes('b') ? <b key={i}>{w}</b> : <span key={i}>{w}</span> })}</>
const PIECES = ['#257de0', '#f47230', '#00b894']

/** The chart as it stands in the file, drawn in points. */
export function Graph({ g, high }: { g: Graph; high: number }) {
  const W = 840, n = g.names.length, many = g.series.length > 1, all = g.series.flatMap(s => s.values), color = (i: number) => (many ? PIECES[i] : '#0b6b5e')
  const labels = all.length <= 24, size = all.length <= 8 ? 16 : 13, head = many ? 34 : 0
  const low = Math.min(...all), top = Math.max(...all), lo = g.shape === 'line' && (low < 0 || low >= top * .6) ? low - (top - low || 1) * .15 : Math.min(0, low), hi = Math.max(0, top), span = hi - lo || 1
  const cut = (s: string, k: number) => (s.length > k ? s.slice(0, k - 1) + '…' : s)
  const legend = many && g.series.map((s, i) => <g key={i} transform={`translate(${i * 240} 6)`}><rect width="13" height="13" rx="3" fill={color(i)} /><text x="20" y="12" fontSize="15">{cut(s.name, 26)}</text></g>)
  let body: ReactNode
  if (g.shape === 'bars') {
    const gutter = Math.min(290, Math.max(...g.names.map(s => s.length)) * size * .52 + 14), room = W - gutter - 100, x = (v: number) => gutter + (lo < 0 ? 60 : 0) + (v - lo) / span * (room - (lo < 0 ? 60 : 0)), slot = (high - head) / n, thick = Math.min(slot * .68, 34) / g.series.length
    body = g.names.map((name, k) => <g key={k}><text x={gutter - 12} y={head + slot * (k + .5) + size * .35} textAnchor="end" fontSize={size}>{cut(name, 38)}</text>
      {g.series.map((s, i) => { const v = s.values[k], y = head + slot * (k + .5) + (i - g.series.length / 2) * thick; return <g key={i}><rect x={Math.min(x(0), x(v))} y={y + .5} width={Math.max(1, Math.abs(x(v) - x(0)))} height={thick - 1.5} fill={color(i)} />{labels && <text x={v < 0 ? x(v) - 7 : x(v) + 7} y={y + thick / 2 + size * .35} textAnchor={v < 0 ? 'end' : 'start'} fontSize={size}>{s.shown[k]}</text>}</g> })}</g>)
  } else {
    const foot = 28, base = high - foot, up = head + 26, y = (v: number) => base - (v - lo) / span * (base - up) - (lo < 0 ? 18 : 0), slot = W / n, thick = slot * (n > 3 ? .59 : .48) / g.series.length
    body = <>{g.names.map((name, k) => <text key={k} x={slot * (k + .5)} y={high - 6} textAnchor="middle" fontSize={size}>{cut(name, Math.max(4, Math.floor(slot / size / .5)))}</text>)}
      <line x1="0" x2={W} y1={g.shape === 'line' ? base : y(0)} y2={g.shape === 'line' ? base : y(0)} stroke="#cfc8bd" />
      {g.series.map((s, i) => g.shape === 'line' ? <g key={i}><polyline fill="none" stroke={color(i)} strokeWidth="2.5" strokeLinejoin="round" points={s.values.map((v, k) => `${slot * (k + .5)},${y(v)}`).join(' ')} />
        {s.values.map((v, k) => <g key={k}><circle cx={slot * (k + .5)} cy={y(v)} r="4.5" fill={color(i)} stroke="#fff" />{labels && <text x={slot * (k + .5)} y={y(v) - 11} textAnchor="middle" fontSize={size}>{s.shown[k]}</text>}</g>)}</g>
        : <g key={i}>{s.values.map((v, k) => { const x = slot * (k + .5) + (i - g.series.length / 2) * thick; return <g key={k}><rect x={x + 1} y={Math.min(y(0), y(v))} width={thick - 2} height={Math.max(1, Math.abs(y(v) - y(0)))} fill={color(i)} />{labels && <text x={x + thick / 2} y={v < 0 ? y(v) + size + 3 : y(v) - 7} textAnchor="middle" fontSize={many ? Math.min(size, 14) : size}>{s.shown[k]}</text>}</g> })}</g>)}</>
  }
  return <svg viewBox={`0 0 ${W} ${high}`} role="img" aria-label={g.says}>{legend}{body}</svg>
}

function Slide({ p, n }: { p: Page; n: number }) {
  const g = p.chart
  return <div className={'slide' + (p.first ? ' front' : '')}>
    <h3 style={{ fontSize: pt(p.big) }}>{p.title}</h3>
    {g ? <div className="within">{g.what && <p style={{ fontSize: pt(15) }}>{g.what}</p>}<Graph g={g} high={(p.note.length ? 300 : 358) - (g.what ? 28 : 0)} />{p.note.length > 0 && <p style={{ fontSize: pt(18) }}><Words t={p.note} /></p>}</div>
      : p.rows ? <div className="within"><table style={{ fontSize: pt(p.small) }}><tbody>{p.rows.map((r, i) => <tr key={i}>{r.map((c, k) => (i ? <td key={k}><Words t={c} /></td> : <th key={k}><Words t={c} /></th>))}</tr>)}</tbody></table></div>
        : <div className="within" style={{ fontSize: pt(p.first ? 20 : p.size) }}>{p.lines.map((l, i) => <p key={i} style={p.first ? undefined : { fontSize: pt(Math.max(p.size - 2 * l.d, 14)), marginLeft: pt(l.d * 31.5 + (l.m ? 27 : 0)) }}>{l.m && !p.first && <span className="mark-of">{l.m}</span>}<Words t={l.t} /></p>)}</div>}
    {!p.first && <small style={{ fontSize: pt(11) }}>{n}</small>}
  </div>
}

/** What a PowerPoint file looks like, before it is saved. It can also be shown on the whole screen. */
export function Slides({ id, fold, children }: { id: number; fold: boolean; children: ReactNode }) {
  const [pages, setPages] = useState<Page[] | null | undefined>(undefined), [at, setAt] = useState(0), stage = useRef<HTMLDivElement>(null), row = useRef<HTMLDivElement>(null)
  useEffect(() => { api<Page[]>(`/slides/${id}`).then(p => setPages(p.length ? p : null)).catch(() => setPages(null)) }, [id])
  useEffect(() => { const c = row.current?.children[at] as HTMLElement | undefined; if (c && row.current) row.current.scrollTo({ left: c.offsetLeft - row.current.clientWidth / 2 + c.clientWidth / 2 }) }, [at])
  if (pages === null) return <>{children}</>
  const n = pages?.length ?? 0, go = (k: number) => setAt(Math.max(0, Math.min(n - 1, k)))
  const key = (e: KeyboardEvent) => {
    const to = ({ ArrowRight: at + 1, PageDown: at + 1, ArrowLeft: at - 1, PageUp: at - 1, Home: 0, End: n - 1, ...(document.fullscreenElement ? { ' ': at + 1, ArrowDown: at + 1, ArrowUp: at - 1 } : {}) } as Record<string, number>)[e.key]
    if (to === undefined || e.ctrlKey || e.metaKey || e.altKey) return
    e.preventDefault(); e.stopPropagation(); go(to)
  }
  return <>{!fold && children}
    <section className="deck" aria-label="Preview of the slides">
      <div className="stage" ref={stage} tabIndex={0} role="group" aria-roledescription="slide" aria-label={pages ? `Slide ${at + 1} of ${n}: ${pages[at].title}` : 'Slides'} onKeyDown={key} onClick={() => { if (document.fullscreenElement) go(at + 1) }}><div className="pane">{pages && <Slide p={pages[at]} n={at + 1} />}</div></div>
      <div className="deckbar"><button className="icon" aria-label="Previous slide" title="Previous slide" disabled={!at} onClick={() => go(at - 1)}><ChevronLeft size={18} /></button><span aria-live="polite">{n ? `${at + 1} of ${n}` : ' '}</span>
        <button className="icon" aria-label="Next slide" title="Next slide" disabled={at >= n - 1} onClick={() => go(at + 1)}><ChevronRight size={18} /></button>
        <button className="pill" onClick={() => { stage.current?.requestFullscreen?.().catch(() => {}); stage.current?.focus() }}><Maximize size={14} />Present</button></div>
      {n > 1 && <div className="strip" ref={row}>{pages!.map((p, i) => <button key={i} className={'pane' + (i === at ? ' on' : '')} aria-label={`Slide ${i + 1}: ${p.title}`} aria-current={i === at || undefined} onClick={() => go(i)}><span aria-hidden="true"><Slide p={p} n={i + 1} /></span></button>)}</div>}
    </section>
    {fold && <details className="behind"><summary>Text of the slides</summary>{children}</details>}</>
}
