import { AlarmClock } from 'lucide-react'
import { useEffect } from 'react'

export type Due = { chat: number; text: string; id: number }
let sound: AudioContext | null = null
/** A page may only make a sound after it was clicked or typed in once, so the sound is made ready then. */
export const ready = () => { try { sound ??= new AudioContext(); if (sound.state === 'suspended') sound.resume().catch(() => {}) } catch { /* this browser has none */ } }

/** Three soft double notes. Made here, so there is no sound file. */
function ring() {
  ready()
  if (!sound) return
  for (let i = 0; i < 6; i++) {
    const at = sound.currentTime + .1 + Math.floor(i / 2) * 1.1 + (i % 2) * .22, o = sound.createOscillator(), g = sound.createGain()
    o.type = 'sine'; o.frequency.value = i % 2 ? 988 : 784
    g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(.22, at + .02); g.gain.exponentialRampToValueAtTime(.001, at + .55)
    o.connect(g).connect(sound.destination); o.start(at); o.stop(at + .6)
  }
}

export function Ring({ due, done, later, open }: { due: Due[]; done: (d: Due) => void; later: (d: Due) => void; open: (d: Due) => void }) {
  const last = due[due.length - 1]
  useEffect(() => { if (last) ring() }, [last?.id])
  return <div className="rings">{due.map(d => (
    <div key={d.id} className="ring" role="alertdialog" aria-label="Reminder"><AlarmClock size={22} />
      <button className="what" title="Open the errand" onClick={() => open(d)}><small>Reminder</small><b>{d.text[0]?.toUpperCase() + d.text.slice(1)}</b></button>
      <button className="btn" onClick={() => later(d)}>In 10 minutes</button><button className="btn main" onClick={() => done(d)}>Done</button></div>))}</div>
}
