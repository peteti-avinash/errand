import { Download, Pause, Play, Plus, Repeat, RotateCcw, Sparkles, Trash2, TriangleAlert } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from './api'
import { Sure } from './bits'
import type { Fail } from './Pages'

type Skill = { name: string; description: string; when: string; web: boolean | null; body: string; own: boolean; on: boolean; code?: boolean; from?: string }
const title = (n: string) => { const t = n.replace(/-/g, ' '); return (t[0].toUpperCase() + t.slice(1)).replace(/\b(ai|pdf|csv|api)\b/gi, x => x.toUpperCase()) }
const START = '---\nname: my-skill\ndescription: What it does, in one sentence.\nwhen: words that start it, separated by commas\nweb: yes\n---\n1. First do this.\n2. Then do that.\n3. Finish with the answer as a short list.\n'

function Row({ s, load, fail, use }: { s: Skill; load: () => void; fail: Fail; use: (t: string) => void }) {
  const [open, setOpen] = useState(false)
  return (
    <li className={'skill' + (s.on ? '' : ' off')}>
      <div className="line"><i className="badge"><Sparkles size={15} /></i>
        <button className="plain" aria-expanded={open} onClick={() => setOpen(!open)}><b>{title(s.name)}</b><small>{s.description}</small></button>
        <button role="switch" aria-checked={s.on} aria-label={`Use ${title(s.name)}`} className={'sw' + (s.on ? ' on' : '')} onClick={() => api('/skills/' + s.name, 'PUT', { on: !s.on }).then(load).catch(fail)}><i /></button></div>
      {open && <div className="body">{s.when && <p className="hint">Starts by itself when you write: {s.when}.</p>}<pre>{s.body}</pre>
        <div className="line">{s.on && <button className="btn" onClick={() => use(`/${s.name} `)}>Use it now</button>}{s.own && <Sure className="btn quiet" label={`Delete ${title(s.name)}`} onYes={() => api('/skills/' + s.name, 'DELETE').then(load).catch(fail)}><Trash2 size={14} />Delete</Sure>}</div></div>}
    </li>)
}

export function SkillsPage({ fail, use }: { fail: Fail; use: (t: string) => void }) {
  const [rows, setRows] = useState<Skill[]>([]), [link, setLink] = useState(''), [found, setFound] = useState<Skill[] | null>(null), [busy, setBusy] = useState(false), [text, setText] = useState<string | null>(null), [read, setRead] = useState('')
  const load = () => { api<Skill[]>('/skills').then(setRows).catch(fail) }
  useEffect(load, [])
  const have = new Set(rows.map(r => r.name)), add = (names: string[]) => api('/skills/add', 'POST', { names }).then(load).catch(fail)
  return (
    <div className="page"><h1>Skills</h1><p className="lead">Know-how for a kind of task. The right one starts by itself, or you type / and its name.</p>
      <ul className="skills">{rows.map(s => <Row key={s.name} {...{ s, load, fail, use }} />)}</ul>
      <section className="card"><h2>Add a plugin or skill from GitHub</h2>
        <p className="hint">Anything in the open SKILL.md format works. Only the text is used: scripts inside are never run. Read a skill before you add it, because I will follow what it says.</p>
        <form className="own" onSubmit={e => { e.preventDefault(); setBusy(true); setFound(null); api<Skill[]>('/skills/look', 'POST', { link }).then(setFound).catch(fail).finally(() => setBusy(false)) }}>
          <input value={link} onChange={e => setLink(e.target.value)} placeholder="https://github.com/name/skills" aria-label="GitHub link" spellCheck={false} /><button className="btn" disabled={busy || !link.trim()}><Download size={15} />{busy ? 'Looking…' : 'Look inside'}</button></form>
        {found && <><ul className="skills">{found.map(s => <li className="skill" key={s.name}><div className="line"><i className="badge"><Sparkles size={15} /></i>
          <button className="plain" aria-expanded={read === s.name} onClick={() => setRead(read === s.name ? '' : s.name)}><b>{title(s.name)}</b><small>{s.description}</small></button>
          <button className="btn" disabled={have.has(s.name)} onClick={() => add([s.name])}>{have.has(s.name) ? 'Added' : 'Add'}</button></div>
          {read === s.name && <div className="body">{s.code && <p className="hint"><TriangleAlert size={14} /> This one comes with scripts, which I don’t run. Parts of it may not work.</p>}<pre>{s.body}</pre></div>}</li>)}</ul>
          {found.length > 1 && <button className="btn" onClick={() => add(found.map(s => s.name))}>Add all {found.length}</button>}</>}</section>
      <section className="card"><h2>Write your own</h2>
        {text === null ? <button className="btn" onClick={() => setText(START)}><Plus size={15} />New skill</button>
          : <form onSubmit={e => { e.preventDefault(); api('/skills', 'POST', { text }).then(() => { setText(null); load() }).catch(fail) }}><textarea className="write" rows={11} value={text} onChange={e => setText(e.target.value)} aria-label="Skill text" spellCheck={false} />
            <div className="line"><button className="btn main">Save</button><button type="button" className="btn quiet" onClick={() => setText(null)}>Cancel</button></div></form>}</section>
    </div>)
}

type Loop = { id: number; chat_id: number; task: string; often: string; next: number; last: number | null; runs: number; active: number }
const when = (t: number) => { const d = new Date(t * 1000), same = d.toDateString() === new Date().toDateString(); return d.toLocaleString(undefined, { ...(same ? {} : { weekday: 'short', day: 'numeric', month: 'short' }), hour: '2-digit', minute: '2-digit' }) }

export function LoopsPage({ fail, openChat, use, beat }: { fail: Fail; openChat: (id: number) => void; use: (t: string) => void; beat: number }) {
  const [rows, setRows] = useState<Loop[] | null>(null)
  useEffect(() => { api<Loop[]>('/loops').then(setRows).catch(fail) }, [beat])
  const set = (l: Loop, b: object) => api('/loops/' + l.id, 'PUT', b).catch(fail)
  return (
    <div className="page"><h1>Loops</h1><p className="lead">Things I do again and again while Errand is open. Just say how often, in any chat.</p>
      {!!rows?.length && <ul className="skills">{rows.map(l => <li key={l.id} className={'skill' + (l.active ? '' : ' off')}><div className="line"><i className="badge"><Repeat size={15} /></i>
        <button className="plain" onClick={() => openChat(l.chat_id)}><b>{l.task}</b><small>{[l.often, l.active ? `next ${l.next * 1000 < Date.now() ? 'now' : when(l.next)}` : 'paused', l.runs ? `ran ${l.runs} ${l.runs === 1 ? 'time' : 'times'}` : ''].filter(Boolean).join(' · ')}</small></button>
        <button className="icon" aria-label="Run now" title="Run now" onClick={() => set(l, { now: true })}><RotateCcw size={16} /></button>
        <button className="icon" aria-label={l.active ? 'Pause' : 'Go on'} title={l.active ? 'Pause' : 'Go on'} onClick={() => set(l, { active: !l.active })}>{l.active ? <Pause size={16} /> : <Play size={16} />}</button>
        <Sure label={`Delete the loop: ${l.task}`} onYes={() => api('/loops/' + l.id, 'DELETE').catch(fail)}><Trash2 size={15} /></Sure></div></li>)}</ul>}
      <section className="card"><h2>{rows?.length ? 'Another one' : 'Start with one of these'}</h2><div className="chips">
        {['Every morning at 8 give me a news brief', 'Check the price of gold in India every 2 hours', 'Every Monday at 9 find jobs for a web developer', 'Tell me when the price of iPhone 17 drops below 70000', 'Remind me to stretch every 45 minutes'].map(t => <button key={t} className="chip" onClick={() => use(t)}>{t}</button>)}</div>
        <p className="hint">If a loop needs your permission, it waits for you. Buying always asks.</p></section>
    </div>)
}
