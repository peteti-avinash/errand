import { useLayoutEffect, useRef, type CSSProperties } from 'react'
import { Bullet, line } from './bits'
import type { Look } from './looks'

// Places in the photos, as shares of the picture's width and height. A sign stands on a roof, or hangs below it when its pole length is negative.
const ROOFS: Record<Look['id'], number[][]> = {
  clear: [], smoke: [],  // behind the glass there is silk and no town: the ideas stand under the message box
  day: [[.215, .665, 50], [.455, .74, 44], [.657, .735, 56], [.862, .62, 46]],
  sunrise: [[.159, .6, -54], [.347, .605, -64], [.569, .62, -58], [.853, .66, -50]],
  dusk: [[.231, .66, 46], [.42, .77, 46], [.641, .68, 46], [.86, .74, 46]],
  night: [[.2, .66, 46], [.481, .88, 46], [.69, .7, 46], [.88, .775, 46]],
}
const START = [.495, .93], PLOTS = [[.64, .8], [.79, .87], [.87, .775], [.945, .9]]
const at = ([x, y]: number[]) => ({ left: `${x * 100}%`, top: `${y * 100}%` })
const px = ([x, y]: number[]) => `${Math.round(x * 2560)} ${Math.round(y * 1600)}`
const arc = (a: number[], b: number[]) => `M${px(a)}Q${px([(a[0] + b[0]) / 2, Math.min(a[1], b[1]) - .055])} ${px(b)}`

export type Idea = { text: string; mode: string; chat?: number }
export const IDEAS: Idea[] = [
  { text: 'Find the three best-rated laptop stands under ₹2,000 and compare them', mode: 'browse' },
  { text: 'Write a polite message to my landlord about a broken tap', mode: 'chat' },
  { text: 'Give me my morning brief', mode: 'auto' },
  { text: 'What should I pack for three days in the hills?', mode: 'chat' }]

/** The photo behind everything. It is still; only the route of the current errand is drawn over it. */
export function Town({ look, ideas, pick, stops, edge, right }: { look: Look['id']; ideas: Idea[]; edge: number; right: number; pick: (i: Idea) => void; stops: string[] | null }) {
  const trip = (stops ?? []).slice(-PLOTS.length)
  // The list on the left covers part of the photo, and a narrow window cuts it off: a sign moves over on its pole to stay visible, and a roof that is too far away gets none
  const wide = Math.max(innerWidth, innerHeight * 1.6), signsAt = ROOFS[look].map(([x, y, pole]) => {
    const mid = (innerWidth - wide) / 2 + x * wide
    return { x, y, pole, over: Math.max(0, edge - (mid - 107)) || Math.min(0, innerWidth - 12 - right - (mid + 107)) }
  }).filter(r => Math.abs(r.over) <= 96)
  // In a small window a roof can be right behind the message box: no sign there
  const signs = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const clear = () => {
      const box = document.querySelector('.composer')?.getBoundingClientRect()
      signs.current?.querySelectorAll<HTMLElement>('.sign').forEach(s => { const r = s.querySelector('span')!.getBoundingClientRect()
        s.style.visibility = box && r.top < box.bottom + 24 && r.bottom > box.top - 24 && r.left < box.right + 12 && r.right > box.left - 12 ? 'hidden' : '' })
    }
    clear()
    addEventListener('resize', clear)
    return () => removeEventListener('resize', clear)
  })
  return (
    <div className="town">
      <div className="plan-of-town">
        {trip.length > 0 && <>
          <svg viewBox="0 0 2560 1600" aria-hidden="true">
            {trip.map((s, i) => { const d = arc(i ? PLOTS[i - 1] : START, PLOTS[i]); return <g key={i + s} style={line(s)}><path className="edge" d={d} pathLength={1} /><path d={d} pathLength={1} /></g> })}
            <circle cx={START[0] * 2560} cy={START[1] * 1600} r="15" />
          </svg>
          <ol aria-label="Sites on this trip">{trip.map((s, i) => <li key={i + s} style={{ ...at(PLOTS[i]), ...line(s) }}><Bullet site={s} size={30} /><span>{s}</span></li>)}</ol></>}
      </div>
      {ideas.length > 0 && <div className="signs" ref={signs}>{signsAt.map(({ x, y, pole, over }, n) => { const i = ideas[n]
        return i && <button key={i.text} className={'sign' + (pole < 0 ? ' under' : '')} style={{ ...at([x, y]), '--stem': Math.abs(pole) + 'px', '--shift': over + 'px', '--n': n } as CSSProperties} onClick={() => pick(i)}><span>{i.text}</span></button> })}</div>}
    </div>)
}
