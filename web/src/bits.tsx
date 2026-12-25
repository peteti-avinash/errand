import { useEffect, useState, type CSSProperties, type KeyboardEvent, type ReactNode } from 'react'
import { flushSync } from 'react-dom'

// Every site gets its own line colour, like on a metro map, and keeps it everywhere in the app.
const LINES = ['#2447f9', '#e4560a', '#d6257d', '#0b8553', '#0a7f95', '#7b3ff2', '#a8660a', '#c2352b']
export const siteColour = (site: string) => {
  let h = 7
  for (const c of site) h = (h * 31 + c.charCodeAt(0)) >>> 0
  return LINES[h % LINES.length]
}
export const line = (site?: string) => (site ? { '--line': siteColour(site) } : {}) as CSSProperties
export const host = (url: string) => url.replace(/^https?:\/\/(www\.)?/, '').split(/[/?#]/)[0]

export const Bullet = ({ site, size = 22 }: { site: string; size?: number }) => (
  <i className="bullet" style={{ ...line(site), width: size, height: size, fontSize: size * 0.52 }} aria-hidden="true">{(site.replace(/^www\./, '')[0] ?? '?').toUpperCase()}</i>)

/** Arrow keys move through a group of choices, as in any other program. */
export function pickNext(e: KeyboardEvent<HTMLElement>) {
  const d = ['ArrowRight', 'ArrowDown'].includes(e.key) ? 1 : ['ArrowLeft', 'ArrowUp'].includes(e.key) ? -1 : 0
  if (!d) return
  const all = [...e.currentTarget.querySelectorAll<HTMLElement>('[role=radio]')], n = all[(all.indexOf(document.activeElement as HTMLElement) + d + all.length) % all.length]
  e.preventDefault(); n?.focus(); n?.click()
}

export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** Runs a change of screen as one movement, where the browser can do that. */
export function morph(change: () => void) {
  const d = document as Document & { startViewTransition?: (f: () => void) => void }
  if (d.startViewTransition && !calm() && !document.hidden) d.startViewTransition(() => flushSync(change))
  else change()
}

/** Asks once more before something is thrown away. */
export function Sure({ label, children, onYes, className = 'icon', yes = 'Delete' }: { label: string; children: ReactNode; onYes: () => void; className?: string; yes?: string }) {
  const [ask, setAsk] = useState(false)
  useEffect(() => { if (ask) { const t = setTimeout(() => setAsk(false), 3500); return () => clearTimeout(t) } }, [ask])
  return ask ? <button className="sure" onClick={() => { setAsk(false); onYes() }} aria-label={`Yes, ${label.toLowerCase()}`}>{yes}</button>
    : <button className={className} aria-label={label} title={label} onClick={() => setAsk(true)}>{children}</button>
}

const DAY = 86400000
export function dayOf(t: number): string {
  const d = new Date(t * 1000), now = new Date(), start = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  if (d.getTime() >= start) return 'Today'
  if (d.getTime() >= start - DAY) return 'Yesterday'
  if (d.getTime() >= start - 6 * DAY) return 'This week'
  return 'Earlier'
}
export function groups<T>(rows: T[], at: (r: T) => number): [string, T[]][] {
  const out: [string, T[]][] = []
  for (const r of rows) {
    const d = dayOf(at(r))
    if (out[out.length - 1]?.[0] === d) out[out.length - 1][1].push(r)
    else out.push([d, [r]])
  }
  return out
}

const web = (u?: string) => (u && /^https?:\/\//i.test(u) ? u.replace(/[<>\s]/g, encodeURIComponent) : '')
/** The things and websites that an answer names become links. The addresses come from the program, which was there, never from the words of the AI. */
export function linked(text: string, links: { name: string; url: string }[] = [], sources: { site: string; url: string }[] = []) {
  for (const { name, url } of links) if (web(url)) text = text.split(`**${name}**`).join(`**[${name.replace(/[[\]\\]/g, '\\$&')}](<${web(url)}>)**`)
  return text.replace(/\nI read [^\n]+\.$/, l => l.replace(/[\w.-]+\.[a-z]{2,}/gi, s => { const u = web(sources.find(x => x.site === s)?.url); return u ? `[${s}](<${u}>)` : s }))
}
