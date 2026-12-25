import { ArrowDownUp, BookOpen, Check, CloudCog, Eye, Flag, Globe, Hand, ListChecks, MessageCircleQuestion, MousePointerClick, ShieldX, TextCursorInput, Undo2, X } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import type { Step } from './api'
import { Bullet, host, line } from './bits'

const ICON: Record<string, typeof Globe> = { open: Globe, click: MousePointerClick, type: TextCursorInput, select: ListChecks, scroll: ArrowDownUp, back: Undo2, read: BookOpen, ask: MessageCircleQuestion, done: Flag }
const SHOWN = new Set(['act', 'approval', 'blocked', 'question', 'user', 'look', 'switch', 'check'])
export const failed = (s: Step) => s.ok === false || s.ok === 0
const short = (t: string, n = 150) => (t.length > n ? t.slice(0, n - 1) + '…' : t)

/** Turns the log's wording into something quick to read, with the names of things in bold. */
export function say(s: Step): ReactNode {
  const d = s.data
  if (s.kind === 'approval') return <>{s.ok ? 'You allowed' : d.answer === 'takeover' ? 'You took over' : d.answer === 'expired' ? 'No answer' : 'You refused'}: {plain(d.summary)}</>
  if (s.kind === 'user') return d.did?.length ? `You did this part: ${d.did.join(', ')}` : 'You had the browser for a while'
  if (s.kind === 'blocked') return `Blocked: ${d.why}`
  if (s.kind === 'question') return `Asked you: ${d.text}`
  if (s.kind === 'look') return failed(s) ? 'Could not make out the screen' : 'Looked at a picture of the page'
  if (s.kind === 'switch' || s.kind === 'check') return d.text
  return plain(d.what ?? '')
}
function plain(text: string): ReactNode {
  let m: RegExpMatchArray | null
  if ((m = text.match(/^Opened (https?:\/\/\S+?|[\w-]+(?:\.[\w-]+)+\S*?)(?:\. |$)/))) return <>Opened <b>{host(m[1])}</b></>
  if ((m = text.match(/^Opened (.+?)(?:\. (?:Now|New|The page)|$)/))) return <>Searched for <b>{short(m[1], 80)}</b></>
  if ((m = text.match(/^Typed? "(.*?)" into (?:[\w ]*?)"(.*?)"/))) return <>Typed <b>{short(m[1], 70)}</b>{m[2] && <> into {short(m[2], 40)}</>}</>
  if ((m = text.match(/^(Press|Pressed|Could not press) (?:[\w ]*?)"(.*?)"/))) return <>{m[1]} <b>{short(m[2], 80)}</b></>
  if ((m = text.match(/^Chose "(.*?)"/))) return <>Chose <b>{short(m[1], 80)}</b></>
  if (/^Read the page/.test(text)) return 'Read the whole page'
  return short(text.replace(/\. (The page changed|New on the page|Now at).*$/, ''))
}

export const stopsOf = (steps: Step[]) => {
  const out: string[] = []
  for (const s of steps) if (s.kind === 'act' && s.data.site && out[out.length - 1] !== s.data.site) out.push(s.data.site)
  return out
}

export function Trip({ steps, live }: { steps: Step[]; live?: boolean }) {
  const [all, setAll] = useState(false)
  const rows = steps.filter(s => SHOWN.has(s.kind) && s.data.do !== 'ask'), last = [...steps].reverse().find(s => s.kind === 'note' || s.kind === 'act')
  const cut = live && !all && rows.length > 7 ? rows.length - 5 : 0
  let site = cut ? rows[cut - 1]?.data.site : ''
  return (
    <ol className={'trip' + (live ? ' live-trip' : '')}>
      {cut > 0 && <li className="more"><button onClick={() => setAll(true)}>Show {cut} earlier steps</button></li>}
      {rows.slice(cut).map((s, i) => {
        const here = s.data.site || site, fresh = here && here !== site
        site = here
        const you = s.kind === 'approval' || s.kind === 'user', bad = failed(s) && !you
        const Icon = you ? Hand : s.kind === 'blocked' ? ShieldX : s.kind === 'look' ? Eye : s.kind === 'switch' ? CloudCog : s.kind === 'question' ? MessageCircleQuestion : s.kind === 'check' ? Check : bad ? X : ICON[s.data.do] ?? Check
        return [fresh && <li key={'s' + i} className="site" style={line(here)}><Bullet site={here} /><b>{here}</b></li>,
          <li key={i} className={'step' + (you ? ' you' : bad ? ' bad' : '')} style={line(here)}><i className="knot"><Icon size={13} /></i><span>{say(s)}</span></li>]
      })}
      {live && <li className="step now" style={line(site)}><i className="knot" /><span className="shimmer">{last?.kind === 'note' ? short(last.data.text, 220) : 'Reading the page…'}</span></li>}
    </ol>)
}
