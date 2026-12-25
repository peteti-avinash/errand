import { ArrowUpRight, Check, ExternalLink, KeyRound, LogOut, Plus, Trash2, UserRound } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, type State } from './api'
import { Bullet, pickNext, Sure } from './bits'
import type { Fail } from './Pages'

/** id: a saved login. Without it, the user signed in there by hand. */
type Place = { id: number | null; account: number; host: string; username: string; at: number | null }
const day = (t: number) => new Date(t * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
const called = (h: string) => h === 'accounts.google.com' ? 'Google' : h.replace(/^www\./, '')

export function Accounts({ st, fail, ask }: { st: State; fail: Fail; ask: (text: string) => void }) {
  const [places, setPlaces] = useState<Place[]>([]), [site, setSite] = useState(''), [who, setWho] = useState(st.account), [own, setOwn] = useState({ address: '', username: '', password: '' }), [saved, setSaved] = useState('')
  const load = () => { (st.places ? api<Place[]>('/places') : api<any[]>('/logins').then(l => l.map(x => ({ ...x, at: x.used })))).then(setPlaces).catch(fail) }
  useEffect(load, [st.accounts.length, st.signing])
  const name = (id: number) => st.accounts.find(a => a.id === id)?.name ?? '', many = st.accounts.length > 1
  const pick = many && <span className="chips" role="radiogroup" aria-label="Account" onKeyDown={pickNext}>{st.accounts.map(a => <button key={a.id} type="button" role="radio" aria-checked={who === a.id} tabIndex={who === a.id ? 0 : -1} className={'chip' + (who === a.id ? ' on' : '')} onClick={() => setWho(a.id)}>{a.name}</button>)}</span>
  const open = (p: Place) => ask(`Open ${p.host === 'accounts.google.com' ? 'YouTube' : p.host}${many ? ` with ${/^account/i.test(name(p.account)) ? name(p.account) : `the ${name(p.account)} account`}` : ''}`)
  return <>
    <section className="card"><h2>Sign in once, stay signed in</h2>
      <p className="hint">This opens an ordinary window of your browser. Sign in there, then press the button here. For Google, YouTube, Gmail and Gemini this is the way that works.</p>
      {pick}
      <form className="own" onSubmit={e => { e.preventDefault(); api('/signin', 'POST', { address: site, account: who }).catch(fail) }}>
        <input value={site} onChange={e => setSite(e.target.value)} placeholder="Google, or another address such as github.com" aria-label="Site to sign in to" spellCheck={false} />
        {st.signing && st.places ? <button type="button" className="btn main" onClick={() => api('/control', 'POST', { to: 'agent' }).catch(fail)}><Check size={15} />I’m signed in, close that window</button>
          : <button className="btn main" disabled={st.signing}><ExternalLink size={15} />{st.signing ? 'Close that window when done' : 'Open sign-in window'}</button>}</form></section>

    <section className="card"><h2>Your accounts</h2>
      <p className="hint">Each account has its own sign-ins, like a separate Chrome. In a message, just say which one: “open YouTube with account 2”, or “open Instagram as” and the user name.</p>
      {st.accounts.map(a => <div className="account" key={a.id}><div className="row"><i className="badge"><UserRound size={16} /></i>
        <div><input className="name" defaultValue={a.name} key={a.name} aria-label="Account name" maxLength={30} onKeyDown={e => e.key === 'Enter' && e.currentTarget.blur()} onBlur={e => { const v = e.target.value.trim(); if (v && v !== a.name) api('/accounts/' + a.id, 'PUT', { name: v }).catch(x => { e.target.value = a.name; fail(x) }); else e.target.value = a.name }} />
          <small>{a.id === st.account ? 'Used unless you name another' : 'Click the name to change it, for example to Work'}</small></div>
        <div className="ctl">{a.id !== st.account && <button className="btn quiet" onClick={() => api('/accounts/' + a.id, 'PUT', { main: true }).catch(fail)}>Use by default</button>}
          {st.places && <Sure className="btn quiet" yes="Sign out" label={`Sign ${a.name} out of every website. Saved logins stay`} onYes={() => { api(`/accounts/${a.id}/signout`, 'POST').then(load).catch(fail) }}><LogOut size={14} />Sign out everywhere</Sure>}
          {a.id !== 1 && <Sure className="btn quiet" label={`Remove ${a.name} with its sign-ins and saved logins`} onYes={() => { setWho(1); api('/accounts/' + a.id, 'DELETE').catch(fail) }}><Trash2 size={14} />Remove</Sure>}</div></div>
        <ul className="places">{places.filter(p => p.account === a.id).map(p => <li key={p.id ?? p.host}><Bullet site={p.host} size={26} /><span><b>{called(p.host)}</b><small>{p.id ? [p.username, 'saved login', p.at ? '' : 'not used yet'].filter(Boolean).join(' · ') : `you signed in yourself${p.at ? ` on ${day(p.at)}` : ''}`}</small></span>
          <button className="btn quiet" onClick={() => open(p)}><ArrowUpRight size={14} />Open</button>
          <Sure label={p.id ? `Delete the login for ${p.host}` : `Take ${called(p.host)} off this list`} onYes={() => api(p.id ? '/logins/' + p.id : `/places?account=${a.id}&host=${encodeURIComponent(p.host)}`, 'DELETE').then(load).catch(fail)}><Trash2 size={15} /></Sure></li>)}
          {!places.some(p => p.account === a.id) && <li className="none">Not signed in anywhere yet.</li>}</ul></div>)}
      <button className="btn" onClick={() => api<{ id: number }>('/accounts', 'POST', {}).then(r => setWho(r.id)).catch(fail)}><Plus size={15} />Add an account</button></section>

    <section className="card"><h2>Save a login</h2>
      <p className="hint">For sites that ask again and again. Encrypted on this computer, never shown again, never seen by the AI, and filled in only on exactly its own address. A second login for the same site goes to the next account by itself.</p>
      {pick}
      <form className="own" autoComplete="off" onSubmit={e => { e.preventDefault(); api<{ name?: string; moved?: boolean }>('/logins', 'POST', { ...own, account: who }).then(r => { setSaved(r.moved ? `Saved for ${own.address} in ${r.name}, because ${name(who)} already has a login there. Say “open ${own.address} with ${r.name}”.` : `Saved for ${own.address}${many ? ` in ${r.name ?? name(who)}` : ''}.`); setOwn({ address: '', username: '', password: '' }); load() }).catch(fail) }}>
        <input value={own.address} onChange={e => setOwn({ ...own, address: e.target.value })} placeholder="Address of the sign-in page" aria-label="Address" spellCheck={false} />
        <input value={own.username} onChange={e => setOwn({ ...own, username: e.target.value })} placeholder="Email or user name" aria-label="Email or user name" autoComplete="off" spellCheck={false} />
        <input type="password" value={own.password} onChange={e => setOwn({ ...own, password: e.target.value })} placeholder="Password" aria-label="Password" autoComplete="new-password" />
        <button className="btn" disabled={!own.address.trim() || !own.password}><KeyRound size={15} />Save</button></form>
      {saved && <p className="yes" role="status">{saved}</p>}</section>
  </>
}
