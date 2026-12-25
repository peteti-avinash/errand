import { Check, ExternalLink, Hand, KeyRound, MessageCircleQuestion } from 'lucide-react'
import { useState } from 'react'
import { api, KIND, money, type Approval, type Run } from './api'
import { Bullet } from './bits'

const CUR: Record<string, string> = { INR: '₹', USD: '$', EUR: '€', GBP: '£', JPY: '¥' }

export function Ask({ a, currency, fail }: { a: Approval; currency: string; fail: (e: unknown) => void }) {
  const [sent, setSent] = useState(false), [typed, setTyped] = useState('')
  const pay = a.kind === 'pay', blind = pay && !a.amount, price = a.amount && a.currency ? money(a.amount, a.currency) : ''
  const say = (answer: string) => { setSent(true); api('/approvals/' + a.id, 'POST', blind && answer === 'yes' ? { answer, amount: +typed } : { answer }).catch(e => { setSent(false); fail(e) }) }
  const press = a.summary.match(/^Press [\w ]*?"(.*)"$/)
  return (
    <section className="ask" role="alertdialog" aria-label={KIND[a.kind] ?? 'Your permission'}>
      <header>{a.site ? <Bullet site={a.site} size={30} /> : <i className="badge"><Hand size={16} /></i>}
        <div><b>{KIND[a.kind] ?? 'Your permission'}?</b><span>{a.site}</span></div></header>
      {price && <strong className="total">{price}</strong>}
      <p>{press ? <>Next, I would press <b>{press[1]}</b>.</> : a.summary + (/[.?!"]$/.test(a.summary) ? '' : '.')} {a.why && a.kind !== 'pay' && <small>{a.why}</small>}</p>
      {!!a.detail?.length && <ul className="seen" aria-label="What the page says">{a.detail.map((d, i, all) => <li key={i} className={/^Chosen: /.test(d) ? 'chosen' : /^Chosen: /.test(all[i + 1] ?? '') && !/[\d:]/.test(d) ? 'over' : ''}>{/^Chosen: /.test(d) && <Check size={14} aria-hidden="true" />}{d}</li>)}</ul>}
      {blind && <label className="blind">I could not read the price. Look at the page and type the total yourself, so your limits still count.
        <span>{CUR[currency] ?? currency}<input type="number" inputMode="decimal" min={0} step="any" value={typed} onChange={e => setTyped(e.target.value)} aria-label="Total on the page" /></span></label>}
      <footer>
        <button className="btn main" disabled={sent || (blind && !(+typed > 0))} onClick={() => say('yes')}>{pay ? `Yes, pay${price ? ' ' + price : ''}` : a.kind === 'login' ? 'Yes, sign in' : 'Allow once'}</button>
        <button className="btn" disabled={sent} onClick={() => say('no')}>Don’t allow</button>
        <button className="btn quiet" disabled={sent} onClick={() => say('takeover')}>I’ll do it myself</button>
        {a.always && <button className="btn quiet" disabled={sent} onClick={() => say('always')}>Always allow on {a.site}</button>}
      </footer>
    </section>)
}

export function Question({ run }: { run: Run }) {
  return (
    <section className="ask" aria-live="polite">
      <header><i className="badge"><MessageCircleQuestion size={18} /></i><div><b>{run.question}</b><span>Type your answer below. Passwords and card numbers go in the browser, never here.</span></div></header>
    </section>)
}

export function YourTurn({ run, signing, account, fail }: { run: Run; signing: boolean; account?: string; fail: (e: unknown) => void }) {
  const [who, setWho] = useState(''), [pw, setPw] = useState(''), [sent, setSent] = useState(false)
  if (signing) return (
    <section className="ask yours" aria-live="polite">
      <header><i className="badge"><KeyRound size={17} /></i><div><b>Sign in in the Chrome window that opened{account ? ` (${account})` : ''}.</b><span>Then press the button here. I close that window, come back to this page and carry on.</span></div></header>
      <footer><button className="btn main" onClick={() => api('/control', 'POST', { to: 'agent' }).catch(fail)}><Check size={15} />I’m signed in, carry on</button></footer>
    </section>)
  if (run.google) return (
    <section className="ask yours" aria-live="polite">
      <header><i className="badge"><KeyRound size={17} /></i><div><b>Sign in to Google{account ? ` for ${account}` : ''}</b><span>{run.why}</span></div></header>
      <footer><button className="btn main" onClick={() => api('/signin', 'POST', {}).catch(fail)}><ExternalLink size={15} />Open Chrome to sign in</button><button className="btn quiet" onClick={() => api('/control', 'POST', { to: 'agent' }).catch(fail)}>Go on without it</button></footer>
    </section>)
  if (run.login) return (
    <section className="ask yours" aria-live="polite">
      <header><i className="badge"><KeyRound size={17} /></i><div><b>Sign in to {run.login}{account ? ` for ${account}` : ''}</b><span>{/did not work/.test(run.why ?? '') ? run.why : 'Save the login here and I sign in now and next time. Or sign in yourself in the browser.'}</span></div></header>
      <form className="login" autoComplete="off" onSubmit={e => { e.preventDefault(); setSent(true); api('/logins', 'POST', { username: who, password: pw, use: true }).then(() => setPw('')).catch(x => { setSent(false); fail(x) }) }}>
        <input value={who} onChange={e => setWho(e.target.value)} placeholder="Email or user name" aria-label="Email or user name" autoComplete="off" spellCheck={false} />
        <input type="password" value={pw} onChange={e => setPw(e.target.value)} placeholder="Password" aria-label="Password" autoComplete="new-password" />
        <button className="btn main" disabled={sent || !pw}>Save and sign in</button>
      </form>
      <small className="fine">Encrypted on this computer. The AI never sees it, and it is only filled in on {run.login}.</small>
      <footer><button className="btn" onClick={() => api('/control', 'POST', { to: 'agent' }).catch(fail)}>I signed in myself, carry on</button><button className="btn quiet" onClick={() => api('/signin', 'POST', { address: run.login }).catch(fail)}><ExternalLink size={15} />Use a Chrome window instead</button></footer>
    </section>)
  return (
    <section className="ask yours" aria-live="polite">
      <header><i className="badge">{/password|sign in|code/i.test(run.why ?? '') ? <KeyRound size={17} /> : <Hand size={17} />}</i><div><b>{run.why || 'You are driving the browser.'}</b><span>I’m waiting. Nothing happens until you hand it back.</span></div></header>
      <footer><button className="btn main" onClick={() => api('/control', 'POST', { to: 'agent' }).catch(fail)}>I’m done, carry on</button></footer>
    </section>)
}
