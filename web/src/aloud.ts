import { api } from './api'

/** Reads one answer at a time. The sound comes from this computer: a browser voice that would send the text to a company is never used. */
let now = 0, turn = 0, audio: HTMLAudioElement | null = null
const heard = new Set<() => void>()
const tell = () => heard.forEach(f => f())
export const onVoice = (f: () => void) => { heard.add(f); return () => { heard.delete(f) } }
export const nowRead = () => now

export function hush() {
  turn++; now = 0; audio?.pause(); audio = null
  if ('speechSynthesis' in window) speechSynthesis.cancel()
  tell()
}

const own = (lang: string) => 'speechSynthesis' in window ? speechSynthesis.getVoices().filter(v => v.localService && v.lang.toLowerCase().startsWith(lang))[0] : undefined
const say = (text: string, voice: SpeechSynthesisVoice) => new Promise<void>((yes, no) => { const u = new SpeechSynthesisUtterance(text); u.voice = voice; u.lang = voice.lang; u.onend = () => yes(); u.onerror = () => no(new Error('The voice of this browser stopped.')); speechSynthesis.speak(u) })
const play = (a: HTMLAudioElement) => new Promise<void>((yes, no) => { a.onended = () => yes(); a.onerror = () => no(new Error('That part could not be played.')); a.onpause = () => { if (!a.ended && audio !== a) yes() }; a.play().catch(no) })

export async function aloud(id: number, wrong: (t: string) => void) {
  if (now === id) return hush()
  hush()
  const mine = turn; now = id; tell(); wrong('')
  try {
    const { parts, lang, voice } = await api<{ parts: string[]; lang: string; voice: boolean }>('/speak/' + id), b = voice ? undefined : own(lang)
    if (!parts.length) throw new Error('There is nothing to read in this answer.')
    if (!voice && !b) throw new Error('This computer has no voice for this language. Installing “espeak-ng” gives it one.')
    let next: HTMLAudioElement | null = null
    for (let n = 0; n < parts.length && mine === turn; n++) {
      if (b) { await say(parts[n], b); continue }
      const a: HTMLAudioElement = next ?? new Audio(`/api/speak/${id}/${n}`)
      next = n + 1 < parts.length ? Object.assign(new Audio(`/api/speak/${id}/${n + 1}`), { preload: 'auto' }) : null
      audio = a; await play(a)
    }
  } catch (e) { if (mine === turn) wrong((e as Error).name === 'NotAllowedError' ? 'The browser wants a click first: press the speaker under the answer.' : (e as Error).message) }
  if (mine === turn) { now = 0; audio = null; tell() }
}
