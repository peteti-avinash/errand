import { Folder, FolderMinus, Paperclip, Plus, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, pickFor, type Chat, type State } from './api'
import { Bullet, host, Sure } from './bits'
import { Chip, upload, type Attached } from './Files'
import type { Fail } from './Pages'

type Project = { id: number; name: string; about: string; files: Attached[]; chats: Chat[] }
const HELP = 'For example: We are two people with a cat. At most ₹25,000 a month, near the metro. Answer in Telugu.'

function NewProject({ fail, done }: { fail: Fail; done: (id: number) => void }) {
  const [name, setName] = useState(''), [about, setAbout] = useState('')
  return (
    <div className="page project"><h1>New project</h1><p className="lead">For errands that belong together, such as a trip, a flat hunt or your shop. What you write and add here counts in all of them.</p>
      <form className="card" onSubmit={e => { e.preventDefault(); api<{ id: number }>('/projects', 'POST', { name, about }).then(r => done(r.id)).catch(fail) }}>
        <label>Name<input value={name} maxLength={60} autoFocus onChange={e => setName(e.target.value)} placeholder="Flat hunt" /></label>
        <label>What should I always know?<textarea rows={4} maxLength={4000} value={about} onChange={e => setAbout(e.target.value)} placeholder={HELP} /></label>
        <button className="btn main" disabled={!name.trim()}>Create the project</button></form></div>)
}

function One({ id, st, fail, openChat, start, close }: { id: number; st: State; fail: Fail; openChat: (id: number) => void; start: () => void; close: () => void }) {
  const [p, setP] = useState<Project | null>(null), [name, setName] = useState(''), [about, setAbout] = useState(''), [saved, setSaved] = useState(false), [loading, setLoading] = useState(0), chooser = useRef<HTMLInputElement>(null), first = useRef(true)
  const load = () => api<Project[]>('/projects').then(all => {
    const it = all.find(x => x.id === id)
    if (!it) return close()
    setP(it)
    if (first.current) { first.current = false; setName(it.name); setAbout(it.about) }  // what is being typed is not overwritten
  }).catch(fail)
  useEffect(() => { load() }, [st.chats, st.projects])
  const save = (b: object) => api('/projects/' + id, 'PUT', b).then(() => { setSaved(true); setTimeout(() => setSaved(false), 2000) }).catch(e => { fail(e); if (p) setName(p.name) })
  const add = async (list: Iterable<File>) => {
    for (const f of [...list].slice(0, 20)) {
      setLoading(n => n + 1)
      try { const a = await upload(f); await api(`/projects/${id}/files/${a.id}`, 'PUT') } catch (e) { fail(e) } finally { setLoading(n => n - 1) }
    }
  }
  if (!p) return <div className="page project" />
  const online = (jobs: string[]) => [...new Set(jobs.map(j => st.providers.find(x => x.id === pickFor(st.settings, j).provider)).filter(x => x && !x.local).map(x => x!.label))].join(' and ')
  const words = online(['chat', 'browse']), papers = online(p.files.some(f => ['picture', 'scan'].includes(f.kind)) ? ['chat', 'vision'] : ['chat'])
  return (
    <div className="page project" onDragOver={e => { if (e.dataTransfer.types.includes('Files')) e.preventDefault() }} onDrop={e => { if (e.dataTransfer.files.length) { e.preventDefault(); add(e.dataTransfer.files) } }}>
      <h1><input className="name" aria-label="Name of the project" value={name} maxLength={60} onChange={e => setName(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur() }} onBlur={() => { if (!name.trim()) setName(p.name); else if (name.trim() !== p.name) save({ name }) }} /></h1>
      <div className="line"><button className="btn main" onClick={start}><Plus size={16} />New errand in this project</button><span className="hint" role="status">{saved ? 'Saved' : ''}</span></div>
      <section className="card"><h2>What should I always know?</h2>
        <textarea rows={5} maxLength={4000} aria-label="What should I always know?" value={about} placeholder={HELP} onChange={e => setAbout(e.target.value)} onBlur={() => { if (about.trim() !== p.about) save({ about }) }} />
        <p className="hint">Counts in every errand of this project. {words ? `${words} gets it with each question, because its model answers.` : 'It stays on this computer.'}</p></section>
      <section className="card"><h2>Files</h2>
        {(p.files.length > 0 || loading > 0) && <div className="files">{p.files.map(f => <Chip key={f.id} f={f} drop={() => api(`/projects/${id}/files/${f.id}`, 'DELETE').catch(fail)} />)}{loading > 0 && <span className="file"><i className="spin" />Reading…</span>}</div>}
        <p className="hint">{p.files.length ? `I use them to answer. ${papers ? `${papers} gets their text with your questions, because its model answers.` : 'They stay on this computer.'}` : 'A contract, a price list, tickets: add them once, then ask about them in any errand of this project.'}</p>
        <button className="btn" disabled={loading > 0 || p.files.length >= 20} onClick={() => chooser.current?.click()}><Paperclip size={15} />Add files</button>
        <input ref={chooser} type="file" hidden multiple aria-label="Files for this project" onChange={e => { const l = [...(e.target.files ?? [])]; e.target.value = ''; add(l) }} /></section>
      {p.chats.length > 0 && <><h2>Errands</h2><ul className="skills">{p.chats.map(c => <li className="skill" key={c.id}><div className="line">{c.page ? <Bullet site={host(c.page)} size={26} /> : <i className="badge"><Folder size={15} /></i>}
        <button className="plain" onClick={() => openChat(c.id)}><b>{c.title}</b><small>{new Date(c.updated * 1000).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })}</small></button>
        <button className="icon" aria-label={`Take ${c.title} out of the project`} title="Take out of the project" onClick={() => api('/chats/' + c.id, 'PUT', { project: null }).catch(fail)}><FolderMinus size={16} /></button></div></li>)}</ul></>}
      <p className="end"><Sure className="btn quiet" label={`Delete the project ${p.name}`} onYes={() => api('/projects/' + id, 'DELETE').then(close).catch(fail)}><Trash2 size={14} />Delete the project</Sure><span className="hint">The errands stay in your list. The files you added here go.</span></p>
    </div>)
}

export function ProjectPage({ tab, go, ...rest }: { tab: string; st: State; fail: Fail; openChat: (id: number) => void; start: (id: number) => void; go: (id: string) => void; close: () => void }) {
  const id = Number(tab)
  return id ? <One key={id} {...rest} id={id} start={() => rest.start(id)} /> : <NewProject fail={rest.fail} done={n => go(String(n))} />
}

/** The name of the open errand: click it to change it. And the project it belongs to. */
export function Heading({ chat, st, fail }: { chat: Chat; st: State; fail: Fail }) {
  const [text, setText] = useState<string | null>(null), all = st.projects ?? []
  const keep = () => { const t = text?.trim(); setText(null); if (t && t !== chat.title) api('/chats/' + chat.id, 'PUT', { title: t }).catch(fail) }
  return <>{text === null ? <button className="title" title="Change the name" onClick={() => setText(chat.title)}><b>{chat.title}</b></button>
    : <input className="title" autoFocus aria-label="Name of this errand" maxLength={80} value={text} onChange={e => setText(e.target.value)} onFocus={e => e.currentTarget.select()} onBlur={keep} onKeyDown={e => { if (e.key === 'Enter') keep(); else if (e.key === 'Escape') setText(null) }} />}
    {all.length > 0 && <label className={'into' + (chat.project ? ' on' : '')} title="Project"><Folder size={14} /><select aria-label="Project" value={chat.project ?? ''} onChange={e => api('/chats/' + chat.id, 'PUT', { project: Number(e.target.value) || null }).catch(fail)}><option value="">No project</option>{all.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}</>
}
