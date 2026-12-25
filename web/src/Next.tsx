import { Pencil } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, type Message } from './api'
import { IDEAS, type Idea } from './Town'

type Step = { label: string; text: string; mode: string }
const AGAIN = /\b(?:news|headlines?|stories|price|prices|weather|forecast|rates?|scores?|gold|silver|bitcoin|stocks?|shares?|trending|brief)\b/i

/** What people mostly want after such an answer. The code picks it, so it costs no AI and no waiting. */
export function after(last: Message, asked: Message | undefined, open: boolean, repeats: boolean): Step[] {
  const out: Step[] = [], n = last.meta.links?.length ?? 0
  if (n > 1) out.push({ label: 'Open the first one', text: 'open the first one', mode: 'auto' }, { label: 'More about the first one', text: 'tell me more about the first one', mode: 'auto' })
  else if (open && last.meta.run && last.content.length < 300 && /\*\* is open\b/.test(last.content)) out.push({ label: 'Summarize this page', text: 'summarize this page', mode: 'auto' })
  if (last.content.length > 900) out.push({ label: 'Make it shorter', text: 'Make that answer shorter: only the most important points', mode: 'chat' })
  if (last.meta.run && asked && !asked.meta.loop && !repeats && AGAIN.test(asked.content)) out.push({ label: 'Do this every morning', text: 'do this every morning at 8', mode: 'auto' })
  return out
}

export function Onward({ steps, go, change }: { steps: Step[]; go: (s: Step) => void; change: () => void }) {
  return <div className="onward" role="group" aria-label="What next">
    {steps.map(s => <button key={s.label} className="btn" onClick={() => go(s)}>{s.label}</button>)}
    <button className="btn quiet" onClick={change}><Pencil size={14} />Change my question</button></div>
}

type Mine = { usual: Idea[]; undone: { chat: number; task: string }[] }

/** The signs on the start page: first what this user asks often and what was left unfinished, then general ideas. It all comes from the chats on this computer. */
export function useIdeas(home: boolean, skip?: number): Idea[] {
  const [mine, setMine] = useState<Mine | null>(null)
  useEffect(() => { if (home) api<Mine>('/foryou').then(setMine).catch(() => {}) }, [home])
  const own: Idea[] = mine ? [...mine.usual, ...mine.undone.filter(u => u.chat !== skip).slice(0, 1).map(u => ({ text: `Not finished: ${u.task}`, mode: '', chat: u.chat }))] : []
  return [...own, ...IDEAS].slice(0, IDEAS.length)
}
