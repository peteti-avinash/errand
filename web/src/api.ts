export type Pick = { provider: string; model: string }
export type Provider = { id: string; label: string; local: boolean; ready: boolean; hint?: string | null; key_url?: string; terms_url?: string; limit?: number | null; used: number; custom?: boolean; base_url?: string }
export type Settings = {
  jobs: Record<string, Pick>; local_model: string; backup: Pick[]; cloud_fallback: boolean; keep_private_local: boolean; show_browser: boolean; ask_sites: boolean; desktop_messages: boolean; local_last: boolean; gpu_wait: boolean
  limits: Record<string, number | null>; spending: { enabled: boolean; currency: string; per_purchase: number; per_day: number }; theme: 'auto' | 'light' | 'dark'; search_url: string; browser: string; improve?: string; improve_apply?: boolean; check_answers?: boolean; notice?: boolean
}
export type Chat = { id: number; title: string; updated: number; page?: string | null; account?: number | null; project?: number | null; pinned?: number }
export type Decision = { kind: string; site: string; summary: string; amount: number | null; currency: string | null; status: string; why?: string }
export type Message = { id: number; chat_id: number; role: 'user' | 'assistant'; content: string; created: number
  meta: { first?: string; aloud?: number; source?: { name: string; url: string }; found?: { name: string; size: number }[]; quiz?: import('./Quiz').QuizData; flash?: import('./Flash').FlashData; chart?: string; batch?: { chat: number; text: string }[]; file?: { kind: string; name: string; of?: number }; panel?: number; feature?: number; made?: { id: number; title: string }; care?: string; remind?: string; tries?: string[]; run?: number; chip?: string; status?: string; provider?: string; model?: string; local?: boolean; tokens?: number; sites?: string[]; seconds?: number; files?: { id: number; name: string; kind: string }[]; links?: { name: string; url: string }[]; sources?: { site: string; url: string }[]; decisions?: Decision[]; account?: string; signin?: { account: number; name: string; address: string }; skill?: string; loop?: number; to?: string; slow?: number; who?: string; error?: string; stopped?: boolean } }
export type Approval = { id: number; chat: number; kind: string; site: string; summary: string; why?: string; detail?: string[]; amount: number | null; currency: string | null; always: boolean }
export type Step = { n: number; kind: string; ok: boolean | number | null; data: Record<string, any> }
export type Run = { id: number | null; chat: number | null; task: string; status: string; control: 'agent' | 'user'; why?: string; question?: string; login?: string; google?: boolean }
export type Account = { id: number; name: string }
export type Want = { kind: 'file' | 'confirm' | 'prompt'; text: string; value?: string; many?: boolean }
export type State = { projects?: { id: number; name: string }[]; want?: Want | null; locked?: boolean; page: string; old: boolean; command: string; accounts: Account[]; account: number; signing: boolean; skills: { name: string; description: string }[]; loops: { id: number; chat_id: number; task: string; often: string; next: number; active: number }[]; settings: Settings; attach?: number; lessons?: boolean; places?: boolean; home?: { cards: number }; improve?: { new: number; now: unknown }; engines?: Record<string, string>; browsers?: { id: string; name: string; found: boolean }[]; providers: Provider[]; jobs: Record<string, string>; chats: Chat[]; busy: number[]; queued: Record<number, string[]>; approvals: Approval[]; control: 'agent' | 'user'; browser: boolean; run: Run | null }

/** The start command of this copy. Known once the app has answered, and needed when it does not. */
let command = localStorage.getItem('command') || 'errand'
export const setCommand = (c: string) => { if (c && c !== command) { command = c; localStorage.setItem('command', c) } }
export const gone = () => `Errand is not running. Start it again in a terminal: ${command}`

export async function api<T = any>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch('/api' + path, { method, headers: body === undefined ? {} : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new Error(gone())
  }
  const d = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(d.error || `Something went wrong (${r.status}).`)
  return d
}

export const KIND: Record<string, string> = {
  pay: 'Pay or place an order', book: 'Confirm a booking', send: 'Send or submit', delete: 'Delete or cancel', personal: 'Give personal details',
  leave: 'Go to another site', file: 'Choose a file', download: 'Download a file', dialog: 'Answer the page', login: 'Sign in with your saved login',
}
export const money = (a: number, c: string) => new Intl.NumberFormat(undefined, { style: 'currency', currency: c, maximumFractionDigits: 2, minimumFractionDigits: a % 1 ? 2 : 0 }).format(a)
export const pickFor = (s: Settings, job: string): Pick => s.jobs[job] ?? { provider: 'local', model: s.local_model }
