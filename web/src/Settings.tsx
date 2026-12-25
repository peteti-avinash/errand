import { ArrowUp, ChevronDown, Cloud, Cpu, ExternalLink, Eye, Globe, KeyRound, Laptop, MessageSquare, Plus, ReceiptText, ShieldCheck, Sparkles, Trash2, UserRound, Wallet } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Accounts } from './Accounts'
import { api, KIND, money, pickFor, type Pick, type Provider, type Settings, type State } from './api'
import { Bullet, Sure } from './bits'
import type { Fail } from './Pages'

const Row = ({ label, hint, icon, children }: { label: string; hint?: string; icon?: ReactNode; children: ReactNode }) => <div className="row">{icon && <i className="badge">{icon}</i>}<div><b>{label}</b>{hint && <small>{hint}</small>}</div><div className="ctl">{children}</div></div>
const Toggle = ({ on, set, label }: { on: boolean; set: (v: boolean) => void; label: string }) => <button role="switch" aria-checked={on} aria-label={label} className={'sw' + (on ? ' on' : '')} onClick={() => set(!on)}><i /></button>
const Pickbox = ({ children, ...p }: React.SelectHTMLAttributes<HTMLSelectElement>) => <span className="pick"><select {...p}>{children}</select><ChevronDown size={15} /></span>

function Choose({ st, value, set }: { st: State; value: Pick; set: (p: Pick) => void }) {
  const [models, setModels] = useState<string[]>([]), [why, setWhy] = useState(''), [text, setText] = useState(value.model), [looking, setLooking] = useState('')
  const ready = st.providers.filter(p => p.ready), here = st.providers.find(p => p.id === value.provider)
  useEffect(() => { setText(value.model) }, [value.model])
  useEffect(() => { let on = true; setWhy(''); setModels([]); api<string[]>(`/providers/${value.provider}/models`).then(m => on && setModels(m)).catch(e => on && setWhy(e.message)); return () => { on = false } }, [value.provider])
  const id = 'm' + value.provider, unlisted = !here?.local && !here?.custom && models.length > 0 && !models.includes(value.model)
  const pick = async (p: string) => {
    if (p === 'local') return set({ provider: p, model: st.settings.local_model })
    setWhy(''); setLooking(`Trying the models of ${st.providers.find(x => x.id === p)?.label ?? p}…`)
    try { set({ provider: p, model: (await api<{ model: string }>(`/providers/${p}/suggest`, 'POST')).model }) } catch (e) { setWhy((e as Error).message) } finally { setLooking('') }
  }
  return (
    <div className="choose">
      <Pickbox value={value.provider} aria-label="Provider" disabled={!!looking} onChange={e => pick(e.target.value)}>
        {ready.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}</Pickbox>
      {models.length > 0 && models.length < 25 ? <Pickbox value={value.model} aria-label="Model" onChange={e => set({ ...value, model: e.target.value })}>{[...new Set([value.model, ...models])].map(m => <option key={m}>{m}</option>)}</Pickbox>
        : <><input list={id} value={text} aria-label="Model" spellCheck={false} onChange={e => { setText(e.target.value); if (models.includes(e.target.value)) set({ ...value, model: e.target.value }) }} onBlur={() => text.trim() && text !== value.model && set({ ...value, model: text.trim() })} />
          <datalist id={id}>{models.map(m => <option key={m} value={m} />)}</datalist></>}
      <span className={'tag' + (here?.local ? '' : ' cloud')} title={here?.local ? 'Nothing leaves this computer' : 'Sent to this provider'}>{here?.local ? <Laptop size={13} /> : <Cloud size={13} />}{here?.local ? 'Stays here' : 'Cloud'}</span>
      {looking ? <small role="status">{looking}</small> : why ? <small className="no">{why}</small> : unlisted && <small className="no">{here?.label} does not offer {value.model} for chat. Choose another one.</small>}
    </div>)
}

function Key({ p, st, save, reload, fail }: { p: Provider; st: State; save: (s: Partial<Settings>) => void; reload: () => void; fail: Fail }) {
  const [key, setKey] = useState(''), [open, setOpen] = useState(false), [note, setNote] = useState<{ ok: boolean; text: string } | null>(null), [model, setModel] = useState(''), [models, setModels] = useState<string[]>([])
  const has = !!p.hint || p.custom
  useEffect(() => { if (open && has) api<string[]>(`/providers/${p.id}/models`).then(setModels).catch(e => setNote({ ok: false, text: e.message })) }, [open, p.hint])
  const store = () => api('/keys/' + p.id, 'PUT', { key }).then(() => { setKey(''); setNote(null); setOpen(true); reload() }).catch(e => setNote({ ok: false, text: e.message }))
  const test = async () => {
    setNote({ ok: true, text: 'Testing…' })
    try { const m = model.trim() || (await api<{ model: string }>(`/providers/${p.id}/suggest`, 'POST')).model; setModel(m); const r = await api(`/providers/${p.id}/test`, 'POST', { model: m }); setNote({ ok: true, text: `Works. ${m} answered in ${r.seconds} s.` }) } catch (e) { setNote({ ok: false, text: (e as Error).message }) }
  }
  return (
    <li className={'key' + (open ? ' open' : '') + (has ? ' has' : '')}>
      <button className="plain" aria-expanded={open} onClick={() => setOpen(!open)}><Bullet site={p.label} size={32} /><span><b>{p.label}</b><small>{p.custom ? p.base_url : p.hint ? `Connected, key ends in ${p.hint}` : 'Not connected'}{p.used ? ` · ${p.used.toLocaleString()} tokens today` : ''}</small></span>{has ? <i className="lamp" /> : <Plus size={16} />}</button>
      {open && <div className="body">
        {!p.custom && <form onSubmit={e => { e.preventDefault(); store() }}><input type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)} placeholder={p.hint ? 'Paste a new key to replace it' : 'Paste your key'} aria-label={`${p.label} key`} /><button className="btn main" disabled={key.trim().length < 8}>Save</button></form>}
        {has && <div className="line"><input list={'t' + p.id} value={model} onChange={e => setModel(e.target.value)} placeholder="Any model" aria-label="Model to test" /><datalist id={'t' + p.id}>{models.map(m => <option key={m} value={m} />)}</datalist><button className="btn" onClick={test}>Test</button></div>}
        {note && <p className={note.ok ? 'yes' : 'no'}>{note.text}</p>}
        {has && <label className="line">Stop after <input type="number" min={0} step={10000} defaultValue={st.settings.limits[p.id] ?? ''} placeholder="no limit" aria-label="Tokens per day" onBlur={e => save({ limits: { ...st.settings.limits, [p.id]: e.target.value ? +e.target.value : null } })} /> tokens a day</label>}
        <div className="line">{p.key_url && <a href={p.key_url} target="_blank" rel="noreferrer noopener">Get a key<ExternalLink size={12} /></a>}{p.terms_url && <a href={p.terms_url} target="_blank" rel="noreferrer noopener">What they do with your data<ExternalLink size={12} /></a>}
          {has && <Sure className="btn quiet" label="Remove this key" onYes={() => api('/keys/' + p.id, 'DELETE').then(reload).catch(fail)}><Trash2 size={14} />Remove</Sure>}</div>
      </div>}
    </li>)
}

function Backup({ st, add }: { st: State; add: (p: Pick) => void }) {
  const [p, setP] = useState<Pick | null>(null)
  return p ? <div className="row"><Choose st={st} value={p} set={setP} /><button className="btn main" onClick={() => { add(p); setP(null) }}>Add</button></div>
    : <button className="btn" onClick={() => setP({ provider: 'local', model: st.settings.local_model })}><Plus size={15} />Add a backup model</button>
}

const TABS = [['accounts', 'Accounts and logins', UserRound], ['models', 'AI models', Sparkles], ['keys', 'API keys', KeyRound], ['spending', 'Spending', Wallet], ['privacy', 'Privacy and browser', ShieldCheck], ['gpu', 'Graphics card', Cpu], ['usage', 'Usage', ReceiptText]] as const
const JOB: Record<string, [string, typeof Globe]> = { chat: ['Answers and writing', MessageSquare], browse: ['Working on websites', Globe], vision: ['Only when a page is unclear', Eye] }

export function SettingsPage({ st, reload, fail, tab: open, setTab, ask }: { ask: (text: string) => void; st: State; reload: () => void; fail: Fail; tab: string; setTab: (t: string) => void }) {
  const s = st.settings, save = (x: Partial<Settings>) => { api('/settings', 'PUT', x).then(reload).catch(fail) }
  const tab = TABS.some(([k]) => k === open) ? open : 'accounts'
  const [gpu, setGpu] = useState<any>(null), [allowed, setAllowed] = useState<any[]>([]), [usage, setUsage] = useState<any[]>([]), [own, setOwn] = useState({ label: '', base_url: '', key: '' }), [sp, setSp] = useState(s.spending)
  const more = () => { api('/gpu').then(setGpu).catch(() => {}); api('/allowed').then(setAllowed).catch(() => {}); api('/usage').then(setUsage).catch(() => {}) }
  useEffect(more, [tab])
  const setJob = (j: string, p: Pick) => save({ jobs: { ...s.jobs, [j]: p } })
  const spend = (x: Partial<typeof sp>, now = true) => { const n = { ...sp, ...x }; setSp(n); if (now) save({ spending: n }) }  // a limit is saved when you leave the field, not at every digit
  const limit = (k: 'per_purchase' | 'per_day', label: string) => <input type="number" inputMode="decimal" min={0} value={sp[k] || ''} placeholder="0" aria-label={label} onChange={e => spend({ [k]: Math.max(0, +e.target.value || 0) }, false)} onBlur={() => spend({})} onKeyDown={e => e.key === 'Enter' && e.currentTarget.blur()} />
  const full = gpu?.total ? gpu.used / gpu.total : 0
  return (
    <div className="page wide"><h1>Settings</h1><p className="lead">Everything is saved as you change it.</p>
      <div className="settings">
        <nav className="tabs-side" aria-label="Settings">{TABS.map(([k, l, I]) => <button key={k} className={tab === k ? 'on' : ''} aria-current={tab === k ? 'page' : undefined} onClick={() => setTab(k)}><I size={16} />{l}</button>)}</nav>
        <div className="panel">
          {tab === 'accounts' && <Accounts st={st} fail={fail} ask={ask} />}
          {tab === 'models' && <>
            <section className="card"><h2>Which model does what</h2>
              {Object.entries(st.jobs).filter(([j]) => JOB[j]).map(([j, l]) => { const [hint, I] = JOB[j]; return <Row key={j} label={l} hint={hint} icon={<I size={16} />}><Choose st={st} value={pickFor(s, j)} set={p => setJob(j, p)} /></Row> })}
              <button className="btn quiet" onClick={() => save({ jobs: Object.fromEntries(Object.keys(st.jobs).map(j => [j, pickFor(s, 'browse')])) })}>Use the browser model for everything</button></section>
            <section className="card"><h2>When a model is not available</h2>
              {s.backup.map((b, i) => <div className="row" key={i}><Bullet site={st.providers.find(p => p.id === b.provider)?.label ?? b.provider} size={32} /><div><b>{b.model}</b><small>{st.providers.find(p => p.id === b.provider)?.label}</small></div>
                <div className="ctl">{i > 0 && <button className="icon" aria-label="Move up" title="Move up" onClick={() => { const n = [...s.backup]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; save({ backup: n }) }}><ArrowUp size={16} /></button>}
                  <button className="icon" aria-label="Remove" title="Remove" onClick={() => save({ backup: s.backup.filter((_, k) => k !== i) })}><Trash2 size={16} /></button></div></div>)}
              <Backup st={st} add={b => save({ backup: [...s.backup, b] })} />
              <Row label="Use this computer when the cloud fails" hint="When a cloud model gives an error or does not begin to answer within 30 seconds, the model on this computer takes over. Nothing extra leaves your computer."><Toggle label="Use this computer when the cloud fails" on={s.local_last} set={v => save({ local_last: v })} /></Row>
              <Row label="Let local work move to the cloud" hint="On: a cloud model from this list takes over when the local one is missing, busy, failing or stuck, and it gets the text of the open page. Off: I wait, or stop and tell you."><Toggle label="Let local work move to the cloud" on={s.cloud_fallback} set={v => save({ cloud_fallback: v })} /></Row></section></>}
          {tab === 'keys' && <>
            <p className="hint">Keys are optional. They are encrypted on this computer and never shown again. Free plans may learn from what you send, so check each provider’s terms.</p>
            <ul className="keys">{[...st.providers].filter(p => p.id !== 'local').sort((a, b) => +(!!b.hint || !!b.custom) - +(!!a.hint || !!a.custom)).map(p => <Key key={p.id} {...{ p, st, save, reload, fail }} />)}</ul>
            <section className="card"><h2>Your own server</h2><p className="hint">Anything that speaks the OpenAI format, such as LM Studio, llama.cpp or vLLM.</p>
              <form className="own" onSubmit={e => { e.preventDefault(); api('/providers', 'POST', own).then(() => { setOwn({ label: '', base_url: '', key: '' }); reload() }).catch(fail) }}>
                <input value={own.label} onChange={e => setOwn({ ...own, label: e.target.value })} placeholder="Name, such as LM Studio" aria-label="Name" /><input value={own.base_url} onChange={e => setOwn({ ...own, base_url: e.target.value })} placeholder="http://localhost:1234/v1" aria-label="Address" />
                <input type="password" autoComplete="off" value={own.key} onChange={e => setOwn({ ...own, key: e.target.value })} placeholder="Key, if it needs one" aria-label="Key" /><button className="btn" disabled={!own.label || !own.base_url}><Plus size={15} />Add</button></form></section></>}
          {tab === 'spending' && <section className="card"><h2>Buying things</h2>
            <Row label="Allow purchases" hint="Even when on, you confirm every payment. The AI cannot change these limits."><Toggle label="Allow purchases" on={sp.enabled} set={v => spend({ enabled: v })} /></Row>
            {sp.enabled && <><Row label="Currency" hint="Prices in another currency are blocked."><Pickbox value={sp.currency} aria-label="Currency" onChange={e => spend({ currency: e.target.value })}>{['INR', 'USD', 'EUR', 'GBP', 'AUD', 'CAD', 'SGD', 'AED', 'JPY', 'CHF'].map(c => <option key={c}>{c}</option>)}</Pickbox></Row>
              <Row label="Most per purchase">{limit('per_purchase', 'Most per purchase')}</Row>
              <Row label="Most per day">{limit('per_day', 'Most per day')}</Row></>}</section>}
          {tab === 'privacy' && <>
            <section className="card"><h2>Privacy and browser</h2>
              <Row label="Keep memory on this computer" hint="Cloud models don’t get to see what I remember about you."><Toggle label="Keep memory on this computer" on={s.keep_private_local} set={v => save({ keep_private_local: v })} /></Row>
              <Row label="Desktop messages" hint="A message from your computer when a reminder is due, a repeated task is done or I need an answer. Off: you see it only here in Errand."><Toggle label="Desktop messages" on={s.desktop_messages} set={v => save({ desktop_messages: v })} /></Row>
              <Row label="Ask before going to another website" hint="Off: I go from site to site to read, without waiting for you. I still ask before I pay, book, send, delete or give your details, and nothing I read is put into an address."><Toggle label="Ask before going to another website" on={s.ask_sites} set={v => save({ ask_sites: v })} /></Row>
              {st.engines && <Row label="Search engine" hint="Google often asks programs to prove they are a person. Then you answer that in the browser, or I use another search engine after a minute and a half."><Pickbox value={s.search_url} aria-label="Search engine" onChange={e => save({ search_url: e.target.value })}>
                {Object.entries(st.engines).map(([n, u]) => <option key={n} value={u}>{n}</option>)}{!Object.values(st.engines).includes(s.search_url) && <option value={s.search_url}>Your own</option>}</Pickbox></Row>}
              {st.browsers && <Row label="Browser" hint="Every browser keeps its own sign-ins, so after a change you sign in again. Firefox and Safari can’t be driven this way."><Pickbox value={s.browser} aria-label="Browser" onChange={e => save({ browser: e.target.value })}>
                {st.browsers.map(b => <option key={b.id} value={b.id} disabled={!b.found && b.id !== s.browser}>{b.name}{b.found ? '' : ' (not installed)'}</option>)}</Pickbox></Row>}
              <Row label="Show the browser window" hint="Best left on. Off: it works hidden, and you watch it here, but many sites refuse hidden browsers and Bing shows them useless results."><Toggle label="Show the browser window" on={s.show_browser} set={v => save({ show_browser: v })} /></Row>
              <Row label="Look"><Pickbox value={s.theme} aria-label="Look" onChange={e => save({ theme: e.target.value as Settings['theme'] })}><option value="auto">Like my computer</option><option value="light">Light</option><option value="dark">Dark</option></Pickbox></Row></section>
            <section className="card"><h2>Always allowed</h2>
              {allowed.map(a => <div className="row" key={a.site + a.kind}><Bullet site={a.site} size={32} /><div><b>{a.site}</b><small>{KIND[a.kind]}</small></div><div className="ctl"><button className="icon" aria-label={`Stop allowing ${a.site}`} title="Stop allowing" onClick={() => api(`/allowed?site=${encodeURIComponent(a.site)}&kind=${a.kind}`, 'DELETE').then(more).catch(fail)}><Trash2 size={16} /></button></div></div>)}
              {!allowed.length && <p className="hint">Nothing. Payments, bookings and deletions can never be on this list.</p>}</section></>}
          {tab === 'gpu' && <section className="card"><h2>Graphics card</h2>
            <div className="gauge"><b>{gpu?.total ? `${(gpu.used / 1024).toFixed(1)} of ${(gpu.total / 1024).toFixed(1)} GB in use` : 'No NVIDIA card found'}</b><span role="meter" aria-label="Graphics memory in use" aria-valuenow={Math.round(full * 100)} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${full * 100}%` }} /></span>
              <small>{gpu && !gpu.ollama ? 'Ollama is not running.' : gpu?.loaded?.length ? `Loaded: ${gpu.loaded.join(', ')}` : 'No model is loaded.'}</small></div>
            <Row label="Free the memory" hint="Unloads the model. The next answer takes a few seconds longer."><button className="btn" onClick={() => api('/gpu/free', 'POST').then(() => setTimeout(more, 800)).catch(fail)}>Free it now</button></Row>
            <Row label="Wait when other programs need it"><Toggle label="Wait when other programs need it" on={s.gpu_wait} set={v => save({ gpu_wait: v })} /></Row></section>}
          {tab === 'usage' && <section className="card"><h2>Usage</h2>{usage.length ? <div className="scroll"><table><thead><tr><th>Day</th><th>Model</th><th>Calls</th><th>Tokens</th><th>Cost</th></tr></thead><tbody>
            {usage.slice(0, 40).map((u, i) => <tr key={i}><td>{u.day}</td><td>{u.model}</td><td>{u.calls}</td><td>{(u.input + u.output).toLocaleString()}</td><td>{u.provider === 'local' ? 'Free' : u.cost ? money(u.cost, 'USD') : 'Not reported'}</td></tr>)}</tbody></table></div> : <p className="hint">No model has been used yet.</p>}</section>}
        </div>
      </div>
    </div>)
}
