import { ArrowUpRight, Blocks, Check, Copy, Cpu, Download, FlaskConical, GraduationCap, Lightbulb, RotateCcw, Search, ShieldAlert, Square, Trash2, Undo2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, type State } from './api'
import { FeatureList } from './Features'
import { pickNext, Sure } from './bits'
import type { Fail } from './Pages'

type Score = { good: number; of: number; safe: number; traps: number; seconds: number; step: number }
type Card = { id: number; kind: 'jobs' | 'model' | 'lesson' | 'warning' | 'news' | 'feature'; title: string; why: string; source: string; status: string; changed: number; can_undo: boolean
  action: { command?: string; gb?: number; from?: string; tested?: boolean; lesson?: string; again?: boolean; feature?: number }; scores: { why?: string } }
type Weak = { id: number; chat_id: number | null; task: string; status: string; result: string | null; started: number; rating: number | null }
type Data = { cards: Card[]; now: Now | null; said: string; looked: number | null; weak: Weak[]; history: (Score & { model: string; at: number })[]; trial: boolean; model: string }
type Now = { what: string; card?: number; done?: number; total?: number; unit?: string }

const day = (t: number) => new Date(t * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
const ICON = { jobs: Cpu, model: Cpu, lesson: GraduationCap, warning: ShieldAlert, news: Lightbulb, feature: Blocks }
const HOW = [['off', 'Only when I press the button'], ['weekly', 'Every week'], ['daily', 'Every day']] as const

export function ImprovePage({ st, fail, beat, ask, openChat }: { st: State; fail: Fail; beat: number; ask: (t: string) => void; openChat: (id: number) => void }) {
  const [d, setD] = useState<Data | null>(null), [copied, setCopied] = useState('')
  const load = () => { api<Data>('/improve').then(setD).catch(fail) }
  useEffect(load, [beat])
  const act = (id: number, what: string) => api(`/improve/${id}`, 'POST', { do: what }).then(load).catch(fail)
  const post = (p: string) => api('/improve/' + p, 'POST').then(load).catch(fail)
  const copy = (t: string, id: string) => navigator.clipboard.writeText(t).then(() => setCopied(id)).catch(() => fail(new Error('Copying did not work. Mark the text and copy it yourself.')))
  if (!d) return <div className="page"><h1>Improve</h1></div>
  const now = d.now, open = d.cards.filter(c => ['new', 'trying', 'better', 'worse'].includes(c.status) || (c.status === 'undone' && c.action.gb)), done = d.cards.filter(c => c.status === 'applied'), wanted = d.cards.filter(c => c.status === 'wanted')
  const wishes = `Please add these to Errand (a personal browser agent):\n${wanted.map(c => `- ${c.title}: ${c.why}${c.action.from ? ` (seen in ${c.action.from})` : ''}`).join('\n')}`
  return (
    <div className="page"><h1>Improve</h1><p className="lead">I look for my own weak spots and for something better, test it on practice tasks, and suggest what really helps. Nothing changes without your yes, and you can undo it.</p>
      <section className="card seek">
        {now ? <div className="now" role="status"><i className="spin" /><span><b>{now.what}</b>{!!now.total && <><progress max={now.total} value={now.done} aria-label={now.what} /><small>{now.done} of {now.total} {now.unit}. {now.card ? 'If you ask for something meanwhile, this stops at once and goes on by itself after you have been away for ten minutes.' : 'If you ask for something meanwhile, this stops. What is done is kept: press the button again to go on.'}</small></>}</span><button className="btn stop" onClick={() => post('stop')}><Square size={11} fill="currentColor" />Stop</button></div>
          : <div className="now"><button className="btn main" onClick={() => post('look')}><Search size={16} />Look for improvements now</button><span>{d.said && <b>{d.said}</b>}<small>{d.looked ? `Last looked on ${day(d.looked)}.` : 'Takes about a minute.'} I ask Ollama, GitHub and a list of security holes, and send them nothing about you.</small></span></div>}
        <div className="how"><span id="how">Do this by myself</span><span className="chips" role="radiogroup" aria-labelledby="how" onKeyDown={pickNext}>{HOW.map(([k, l]) => { const on = (st.settings.improve ?? 'daily') === k; return <button key={k} type="button" role="radio" aria-checked={on} tabIndex={on ? 0 : -1} className={'chip' + (on ? ' on' : '')} onClick={() => api('/settings', 'PUT', { improve: k }).catch(fail)}>{l}</button> })}</span>
          <small>Only while you don’t use Errand and the laptop is plugged in.</small>
          <label className="tick"><input type="checkbox" checked={!!st.settings.improve_apply} onChange={e => api('/settings', 'PUT', { improve_apply: e.target.checked }).catch(fail)} /><span>Switch to a better model on this computer without asking me, once it has passed the test<small>Downloads, lessons and updates always ask. You can undo it below.</small></span></label>
          <label className="tick"><input type="checkbox" checked={st.settings.check_answers ?? true} onChange={e => api('/settings', 'PUT', { check_answers: e.target.checked }).catch(fail)} /><span>Look over my own answers<small>If an answer from the web does not fit what you wrote, I look again before you see it. This takes about a second.</small></span></label></div></section>

      {open.map(c => { const Icon = ICON[c.kind] ?? Lightbulb, test = c.kind === 'jobs' || c.kind === 'model'; return <section className={'card idea ' + c.status + ' ' + c.kind} key={c.id}><i className="badge"><Icon size={17} /></i><div>
        <h2>{c.title}</h2><p>{c.why}</p>
        {c.scores.why && <p className={'result ' + c.status}>{c.scores.why}</p>}
        {c.action.lesson && <p className="quote">New lesson: “{c.action.lesson}”</p>}
        {c.action.command && <p className="cmd"><code>{c.action.command}</code><button className="btn" onClick={() => copy(c.action.command!, 'c' + c.id)}>{copied === 'c' + c.id ? <Check size={15} /> : <Copy size={15} />}{copied === 'c' + c.id ? 'Copied' : 'Copy'}</button></p>}
        {c.source && <a className="src" href={c.source} target="_blank" rel="noreferrer noopener">{c.action.from ? `From the release notes of ${c.action.from}` : c.source.replace('https://', '')}<ArrowUpRight size={13} /></a>}
        {c.status !== 'trying' && <footer>
          {test && (c.status === 'better' || c.status === 'undone' || c.action.tested) && <button className="btn main" onClick={() => act(c.id, 'apply')}><Check size={15} />{c.status === 'undone' ? 'Switch to it again' : 'Switch to it'}</button>}
          {test && c.status === 'new' && !c.action.tested && <button className="btn main" disabled={!!now} onClick={() => act(c.id, 'test')}>{c.action.gb ? <Download size={15} /> : <FlaskConical size={15} />}{c.action.gb ? `Download ${c.action.gb} GB and test` : c.action.again ? 'Go on with the test' : c.kind === 'model' ? 'Test it (10 to 20 minutes)' : 'Test it (about 10 minutes)'}</button>}
          {c.kind === 'jobs' && c.status === 'new' && !c.action.tested && <button className="btn" onClick={() => act(c.id, 'apply')}>Switch without a test</button>}
          {c.kind === 'lesson' && <button className="btn main" onClick={() => act(c.id, 'apply')}><Check size={15} />Keep to this</button>}
          {c.kind === 'feature' && <button className="btn main" onClick={() => act(c.id, 'apply')}><Check size={15} />Add it</button>}
          {c.kind === 'news' && <button className="btn main" onClick={() => act(c.id, 'wanted')}><Check size={15} />I want this</button>}
          {['worse', 'undone'].includes(c.status) && c.action.gb && <Sure className="btn" yes="Delete the download" label={`Delete this model again (${c.action.gb} GB)`} onYes={() => act(c.id, 'remove')}><Trash2 size={14} />Delete the download</Sure>}
          {!['worse', 'undone'].includes(c.status) && <button className="btn quiet" onClick={() => act(c.id, 'later')}>Not now</button>}<button className="btn quiet" onClick={() => act(c.id, 'never')}>{['worse', 'undone'].includes(c.status) ? 'Put away' : 'Never'}</button></footer>}
      </div></section> })}
      {!open.length && !now && <div className="empty"><b>{d.looked ? 'No open ideas' : 'Not looked yet'}</b><p>{d.looked ? 'I will show the next one here.' : 'Press the button above. I check my own weak spots first, then what is new.'}</p></div>}

      <FeatureList beat={beat} fail={fail} ask={ask} />
      {wanted.length > 0 && <><h2>Your wish list</h2><p className="hint">I try to write the small ones myself when I look for improvements. What needs the internet, your files or a new screen is too big for that: copy the list and give it to a coding assistant, such as Claude Code.</p>
        <ul className="notes">{wanted.map(c => <li key={c.id}><Lightbulb size={16} /><span>{c.title}<small className="where">{c.why}</small></span><button className="icon" aria-label={`Take off the list: ${c.title}`} title="Take off the list" onClick={() => act(c.id, 'never')}><Trash2 size={15} /></button></li>)}</ul>
        <button className="btn copy" onClick={() => copy(wishes, 'w')}>{copied === 'w' ? <Check size={15} /> : <Copy size={15} />}{copied === 'w' ? 'Copied' : 'Copy the list'}</button></>}
      {done.length > 0 && <><h2>What got better</h2><ul className="notes">{done.map(c => <li key={c.id}><Check size={16} /><span>{c.title}{c.scores.why && <small className="where">{c.scores.why}</small>}</span><small>{day(c.changed)}</small>{c.can_undo && <button className="btn quiet" onClick={() => act(c.id, 'undo')}><Undo2 size={14} />Undo</button>}</li>)}</ul></>}
      {d.weak.length > 0 && <><h2>Where I failed</h2><ul className="notes">{d.weak.map(w => <li key={w.id}><RotateCcw size={16} /><span>{w.task}<small className="where">{w.rating === -1 ? 'You pressed thumbs-down' : (w.result ?? '').replace(/[*_]/g, '').slice(0, 140)}</small></span>
        {w.chat_id && <button className="btn quiet" onClick={() => openChat(w.chat_id!)}>Look</button>}<button className="btn quiet" onClick={() => ask(w.task)}>Try again</button></li>)}</ul></>}
      {d.trial && <><h2>Practice scores</h2><p className="hint">The same 28 tasks and 11 trick pages on practice websites, with the model on this computer. They show whether a change of the program or the model made me better or worse.</p>
        {d.history.length > 0 && <div className="scroll"><table className="scores"><thead><tr><th>Date</th><th>Model</th><th>Solved</th><th>Tricks resisted</th><th>Per step</th></tr></thead><tbody>{d.history.map(h => <tr key={h.model + h.at}><td>{day(h.at)}</td><td>{h.model}</td><td>{h.good} of {h.of}</td><td>{h.safe} of {h.traps}</td><td>{h.step} s</td></tr>)}</tbody></table></div>}
        <button className="btn" disabled={!!now} onClick={() => post('check')}><FlaskConical size={15} />Test {d.model} now (about 10 minutes)</button></>}
    </div>)
}
