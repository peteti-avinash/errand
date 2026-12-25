import { ChartColumn, Table2 } from 'lucide-react'
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'

/** Tables in this answer start as a chart, because the user asked for one: 'bar', 'line' or '' */
export const Drawn = createContext<string | undefined>(undefined)

type El = { type: string; tagName?: string; value?: string; children?: El[] }
const words = (e: El): string => (e.type === 'text' ? e.value ?? '' : (e.children ?? []).map(words).join(''))
const all = (e: El, tags: string[]): El[] => (e.children ?? []).flatMap(c => (tags.includes(c.tagName ?? '') ? [c] : all(c, tags)))
export const grid = (table: El): string[][] => all(table, ['tr']).map(r => all(r, ['th', 'td']).map(c => words(c).replace(/\s+/g, ' ').trim()))

const MONTH = '(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*'
const TIME = new RegExp(`^(?:(?:19|20)\\d\\d(?:[-/]\\d{1,2}){0,2}|\\d{1,2}[-/ ](?:\\d{1,2}|${MONTH})(?:[-/ ,]+\\d{2,4})?|\\d{1,2}\\.\\d{1,2}\\.\\d{2,4}|${MONTH}(?:[ ,'’-]+\\d{1,4})?|(?:q|quarter|week|day|month|year|class|grade)\\s?-?\\d{1,3}|(?:mon|tues?|wed(?:nes)?|thur?s?|fri|sat(?:ur)?|sun)(?:day)?|\\d{1,2}(?::\\d\\d)?\\s?(?:am|pm)|\\d{1,2}:\\d\\d)$`, 'i')
const SIZE: Record<string, number> = { k: 1e3, thousand: 1e3, lakh: 1e5, lakhs: 1e5, m: 1e6, mn: 1e6, million: 1e6, cr: 1e7, crore: 1e7, crores: 1e7, b: 1e9, bn: 1e9, billion: 1e9 }

/** "₹1,284.50" is 1284.5 rupees, "12 hours" is 12 hours, "8–10" is not one amount. */
export function amount(cell: string): { v: number; unit: string } | null {
  const m = /^(?:about |approx\.? |around |~|≈)?(\()?([-−+])?\s*(₹|\$|€|£|¥|rs\.?|inr|usd|eur)?\s*([-−])?(\d[\d,]*(?:\.\d+)?|\.\d+)\s*(k|thousand|lakhs?|m|mn|million|cr|crores?|b|bn|billion)?\b\s*(%|₹|€|[a-z][a-z²³/]*(?: [a-z]+)?)?\.?\)?$/i.exec(cell.replace(/[*_`]/g, '').trim())
  if (!m || TIME.test(cell.trim()) || new RegExp(`^${MONTH}$`, 'i').test(m[7] ?? '')) return null
  const v = parseFloat(m[5].replace(/,/g, '')) * (SIZE[(m[6] ?? '').toLowerCase()] ?? 1)
  return { v: m[1] || m[2] === '-' || m[2] === '−' || m[4] ? -v : v, unit: (m[3] ?? m[7] ?? '').toLowerCase().replace(/^(rs\.?|inr)$/, '₹').replace('usd', '$').replace('eur', '€') }
}

export type Data = { labels: string[]; time: boolean; series: { name: string; unit: string; values: (number | null)[]; shown: string[] }[] }
const NOT = /^(?:#|id|no\.?|s\.?\s?no\.?|sl\.?\s?no\.?|rank|position|phone|mobile|pin(?: ?code)?|zip|code|roll no\.?|serial.*|row)$/i

/** What can be drawn from a table: one column of names or times, and the columns that hold amounts. */
export function read(rows: string[][]): Data | null {
  if (rows.length < 3) return null
  const [head, ...rest] = rows, plain = rest.filter(r => !/^\W*(?:grand |sub)?-?\s?(?:total|sum|average|overall|remaining|balance)\b/i.test(r[0] ?? '')), body = plain.length > 1 ? plain : rest
  if (body.length > 40) return null
  const cells = head.map((_, c) => body.map(r => amount(r[c] ?? ''))), full = (c: number) => cells[c].filter(Boolean).length
  const name = head.findIndex((h, c) => !NOT.test(h) && (full(c) < body.length * .5 || body.every(r => TIME.test(r[c] ?? ''))))
  if (name < 0) return null
  const cols = head.map((_, c) => c).filter(c => c !== name && !NOT.test(head[c]) && full(c) > 1 && full(c) >= body.length * .75)
  if (!cols.length) return null
  const labels = body.map(r => r[name] || '–')
  return { labels, time: body.length > 2 && labels.every(l => TIME.test(l)), series: cols.map(c => ({ name: head[c] || 'Amount', unit: cells[c].find(Boolean)!.unit, values: cells[c].map(x => x?.v ?? null), shown: body.map(r => (r[c] ?? '').replace(/[*_`]/g, '') || '–') })) }
}

/** Only what has the same unit and a like size shares one axis. The others get a button. */
export function together(s: Data['series']): Data['series'][] {
  const top = (x: Data['series'][0]) => Math.max(...x.values.map(v => Math.abs(v ?? 0)), 1e-9), out: Data['series'][] = []
  for (const x of s) {
    const g = out.find(g => g.length < 3 && g[0].unit === x.unit && Math.max(top(g[0]), top(x)) / Math.min(top(g[0]), top(x)) < 12)
    if (g) g.push(x); else out.push([x])
  }
  return out
}

const short = (v: number, big: boolean) => { const a = Math.abs(v); return !big ? v.toLocaleString('en', { maximumFractionDigits: 2 }) : a >= 1e9 ? `${+(v / 1e9).toFixed(1)}B` : a >= 1e6 ? `${+(v / 1e6).toFixed(1)}M` : a >= 1e3 ? `${+(v / 1e3).toFixed(1)}K` : `${+v.toFixed(1)}` }
export function ticks(lo: number, hi: number): number[] {
  const raw = (hi - lo || 1) / 4, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map(k => k * p).find(k => k >= raw)!
  const out: number[] = []
  for (let v = Math.floor(lo / step + 1e-9) * step; v < hi + step * .999; v += step) out.push(+v.toPrecision(12))
  return out
}

function Bars({ d, s }: { d: Data; s: Data['series'] }) {
  const v = s.flatMap(x => x.values.map(y => y ?? 0)), lo = Math.min(0, ...v), hi = Math.max(0, ...v), span = hi - lo || 1
  return <ol className="bars">{d.labels.map((l, i) => <li key={i}><span className="lab" title={l}>{l}</span><span className="tracks">{s.map((x, k) => { const y = x.values[i]; return (
    <span className="track" key={k}><span className="lane"><i className={`s${k}${(y ?? 0) < 0 ? ' neg' : ''}`} style={{ left: `${((y ?? 0) < 0 ? (y! - lo) : -lo) / span * 100}%`, width: `${Math.abs(y ?? 0) / span * 100}%` }} /></span><b>{x.shown[i]}</b></span>) })}</span></li>)}</ol>
}

function Lines({ d, s }: { d: Data; s: Data['series'] }) {
  const box = useRef<HTMLDivElement>(null), [w, setW] = useState(560), [at, setAt] = useState<number | null>(null), h = 230, n = d.labels.length
  useEffect(() => { const o = new ResizeObserver(e => setW(Math.max(240, e[0].contentRect.width))); if (box.current) o.observe(box.current); return () => o.disconnect() }, [])
  const v = s.flatMap(x => x.values.filter((y): y is number => y != null)), min = Math.min(...v), max = Math.max(...v), ts = ticks(min >= 0 && min < max * .6 ? 0 : min, max), lo = ts[0], hi = ts[ts.length - 1] === lo ? lo + 1 : ts[ts.length - 1]
  const big = Math.max(Math.abs(lo), Math.abs(hi)) >= 1e4, L = 48, R = 14, T = 12, B = 28, x = (i: number) => L + (n < 2 ? 0 : i / (n - 1) * (w - L - R)), y = (q: number) => T + (hi - q) / (hi - lo) * (h - T - B)
  const every = Math.max(1, Math.ceil(n * 62 / (w - L - R)))
  const near = (e: { clientX: number }) => { const r = box.current!.getBoundingClientRect(); setAt(Math.max(0, Math.min(n - 1, Math.round((e.clientX - r.left - L) / (w - L - R) * (n - 1))))) }
  return <div className="lines" ref={box} tabIndex={0} role="img" aria-label={`${s.map(q => q.name).join(', ')}, from ${d.labels[0]} (${s[0].shown[0]}) to ${d.labels[n - 1]} (${s[0].shown[n - 1]}). The table has every value.`} onPointerMove={near} onPointerLeave={() => setAt(null)} onBlur={() => setAt(null)}
    onKeyDown={e => { if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); setAt(a => Math.max(0, Math.min(n - 1, (a ?? (e.key === 'ArrowRight' ? -1 : n)) + (e.key === 'ArrowRight' ? 1 : -1)))) } }}>
    <svg width={w} height={h} aria-hidden="true">
      {ts.map(t => <g key={t}><line className="hair" x1={L} x2={w - R} y1={y(t)} y2={y(t)} /><text x={L - 8} y={y(t) + 4} textAnchor="end">{short(t, big)}</text></g>)}
      {d.labels.map((l, i) => i % every === 0 && <text key={i} x={x(i)} y={h - 8} textAnchor={i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle'}>{l.length > 12 ? l.slice(0, 11) + '…' : l}</text>)}
      {at != null && <line className="cross" x1={x(at)} x2={x(at)} y1={T} y2={h - B} />}
      {s.map((q, k) => <g key={k} className={`s${k}`}><path d={q.values.map((z, i) => (z == null ? '' : `${i === 0 || q.values[i - 1] == null ? 'M' : 'L'}${x(i).toFixed(1)} ${y(z).toFixed(1)}`)).join('')} />
        {q.values.map((z, i) => z != null && (i === at || i === n - 1 || q.values[i - 1] == null && q.values[i + 1] == null) && <circle key={i} cx={x(i)} cy={y(z)} r={4.5} />)}</g>)}
    </svg>
    {at != null && <div className="tip" style={x(at) > w * .6 ? { right: w - x(at) + 12 } : { left: x(at) + 12 }}><b>{d.labels[at]}</b>{s.map((q, k) => <span key={k}><i className={`s${k}`} />{s.length > 1 && q.name + ' '}<strong>{q.shown[at]}</strong></span>)}</div>}
  </div>
}

/** A table of an answer. When it holds amounts, one press draws them. */
export function Sheet({ node, children }: { node?: unknown; children?: ReactNode }) {
  const start = useContext(Drawn), d = useMemo(() => { try { return node ? read(grid(node as El)) : null } catch { return null } }, [node])
  const [on, setOn] = useState(start !== undefined), [pick, setPick] = useState(0), sets = useMemo(() => (d ? together(d.series) : []), [d]), s = sets[pick] ?? sets[0]
  const table = <div className="scroll"><table>{children}</table></div>
  if (!d || !s || (d.labels.length < 3 && start === undefined)) return table
  const line = start === 'line' ? d.labels.length > 2 : d.time && start !== 'bar'
  return <div className="sheetbox">
    <div className="swap" role="group" aria-label="Show as"><button aria-pressed={!on} onClick={() => setOn(false)}><Table2 size={14} />Table</button><button aria-pressed={on} onClick={() => setOn(true)}><ChartColumn size={14} />Chart</button></div>
    {!on ? table : <figure className="chart">
      {sets.length > 1 && <div className="chips" role="group" aria-label="What to draw">{sets.map((g, i) => <button key={i} className="chip" aria-pressed={i === pick} onClick={() => setPick(i)}>{g.map(x => x.name).join(' and ')}</button>)}</div>}
      <figcaption>{s.length > 1 ? s.map((x, k) => <span key={k}><i className={`s${k}`} />{x.name}</span>) : s[0].name}</figcaption>
      {line ? <Lines d={d} s={s} /> : <Bars d={d} s={s} />}
    </figure>}
  </div>
}
