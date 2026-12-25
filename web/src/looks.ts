import clear from './small-clear.webp'
import smoke from './small-smoke.webp'
import day from './small-day.webp'
import dusk from './small-dusk.webp'
import night from './small-night.webp'
import sunrise from './small-sunrise.webp'

// Glass in light and dark, and four photos, each with its own colours for the app. The server only knows light or dark; which of the two you like best is kept in this browser.
export const LOOKS = [
  { id: 'clear', label: 'Glass', theme: 'light', small: clear }, { id: 'smoke', label: 'Dark glass', theme: 'dark', small: smoke },
  { id: 'sunrise', label: 'Sea village', theme: 'light', small: sunrise }, { id: 'day', label: 'Old town', theme: 'light', small: day },
  { id: 'dusk', label: 'Cape Town', theme: 'dark', small: dusk }, { id: 'night', label: 'City at night', theme: 'dark', small: night }] as const
export type Look = (typeof LOOKS)[number]
export const isGlass = (l: Look) => l.id === 'clear' || l.id === 'smoke'

const dark = matchMedia('(prefers-color-scheme: dark)')
export function lookFor(theme: string): Look {
  const t = theme === 'auto' ? (dark.matches ? 'dark' : 'light') : theme, mine = LOOKS.filter(l => l.theme === t)
  let kept: string | null = null
  try { kept = localStorage.getItem('style-' + t) } catch { /* private window */ }
  return mine.find(l => l.id === kept) ?? mine[0]
}
export const keep = (l: Look) => { try { localStorage.setItem('style-' + l.theme, l.id) } catch { /* private window */ } }
export const onSystemChange = (f: () => void) => { dark.addEventListener('change', f); return () => dark.removeEventListener('change', f) }
