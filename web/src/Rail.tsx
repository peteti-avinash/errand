import { Brain, Cloud, LayoutGrid, Folder, FolderPlus, History, Laptop, Palette, PanelLeft, Pin, Plus, Repeat, Settings as Gear, Sparkles, Trash2, TrendingUp } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, pickFor, type Chat, type State } from './api'
import { groups, Sure } from './bits'
import { LOOKS, type Look } from './looks'

type Hit = { chat: number; message: number; title: string; bit: string }
export type View = 'chat' | 'board' | 'project' | 'skills' | 'loops' | 'memory' | 'improve' | 'activity' | 'settings'
const NAV = [['board', 'Home', LayoutGrid], ['skills', 'Skills', Sparkles], ['loops', 'Loops', Repeat], ['memory', 'Memory', Brain], ['improve', 'Improve', TrendingUp], ['activity', 'Activity', History], ['settings', 'Settings', Gear]] as const

export function Rail({ st, chat, view, tab, fail, jump, slim, toggle, go, openChat, remove, look, setLook }: { st: State; chat: number | null; view: View; tab: string; fail: (e: unknown) => void; jump: (chat: number, message: number) => void; slim: boolean; toggle: () => void
  go: (v: View, tab?: string) => void; openChat: (id: number | null) => void; remove: (id: number) => void; look: Look; setLook: (l: Look) => void }) {
  const waiting = st.approvals.length > 0 || ['question', 'yours'].includes(st.run?.status ?? '')
  const mine = pickFor(st.settings, 'browse'), talk = pickFor(st.settings, 'chat')
  const cloud = [talk, mine].map(p => st.providers.find(x => x.id === p.provider)).find(p => p && !p.local)
  const spare = !cloud && st.settings.cloud_fallback ? st.settings.backup.map(b => st.providers.find(x => x.id === b.provider)).find(p => p && !p.local) : undefined
  const [pick, setPick] = useState(false), box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!pick) return
    const out = (e: Event) => { if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setPick(false) }
    addEventListener('pointerdown', out); addEventListener('keydown', out)
    return () => { removeEventListener('pointerdown', out); removeEventListener('keydown', out) }
  }, [pick])
  const [hits, setHits] = useState<{ q: string; rows: Hit[] }>({ q: '', rows: [] })
  const [find, setFind] = useState(''), rows = find.trim() ? st.chats.filter(c => c.title.toLowerCase().includes(find.trim().toLowerCase())) : st.chats
  useEffect(() => {
    const q = find.trim()
    if (q.length < 3) return
    const t = setTimeout(() => api<Hit[]>('/find', 'POST', { text: q }).then(rows => setHits({ q, rows })).catch(() => {}), 220)
    return () => clearTimeout(t)
  }, [find])
  const said = find.trim().length > 2 ? hits.rows.filter(h => !rows.some(c => c.id === h.chat)) : [], pinned = rows.filter(c => c.pinned)
  const days: [string, Chat[]][] = [...(pinned.length ? [['Pinned', pinned] as [string, Chat[]]] : []), ...groups(rows.filter(c => !c.pinned), c => c.updated)]
  return (
    <aside className={'rail' + (slim ? ' slim' : '')}>
      <div className="brand"><img src="/favicon.svg" alt="" /><b>Errand</b><button className="icon" aria-label={slim ? 'Show the list' : 'Make the list smaller'} title={slim ? 'Show the list' : 'Make smaller'} onClick={toggle}><PanelLeft size={17} /></button></div>
      <button className="btn main new" onClick={() => openChat(null)} title="New errand"><Plus size={17} strokeWidth={2.4} /><span>New errand</span></button>
      {st.chats.length > 4 && !slim && <input className="find" type="search" value={find} onChange={e => setFind(e.target.value)} onKeyDown={e => { if (e.key === 'Escape') { setFind(''); e.currentTarget.blur() } }} placeholder="Search your errands" aria-label="Search your errands" title="Ctrl+K" />}
      <nav className="chats" aria-label="Earlier errands">
        {st.projects && !find.trim() && <section className="projects"><h2>Projects<button className="icon" aria-label="New project" title="New project" onClick={() => go('project')}><FolderPlus size={15} /></button></h2>
          {st.projects.map(p => <div key={p.id} className={'chatrow' + (view === 'project' && tab === String(p.id) ? ' on' : '')}><button onClick={() => go('project', String(p.id))} title={p.name}><Folder size={15} /><span>{p.name}</span></button></div>)}</section>}
        {days.map(([day, rows]) => <section key={day}><h2>{day}</h2>
          {rows.map(c => (
            <div key={c.id} className={'chatrow' + (c.id === chat && view === 'chat' ? ' on' : '')}>
              <button onClick={() => openChat(c.id)} title={c.title}>{st.busy.includes(c.id) && <i className={'dot' + (waiting && st.run?.chat === c.id ? ' hey' : '')} />}<span>{c.title}</span></button>
              <button className={'icon' + (c.pinned ? ' held' : '')} aria-pressed={!!c.pinned} aria-label={`Pin ${c.title}`} title={c.pinned ? 'Unpin' : 'Pin to the top'} onClick={() => api('/chats/' + c.id, 'PUT', { pinned: !c.pinned }).catch(fail)}><Pin size={14} /></button>
              <Sure label={`Delete ${c.title}`} onYes={() => remove(c.id)}><Trash2 size={14} /></Sure>
            </div>))}</section>)}
        {said.length > 0 && <section className="said"><h2>In the messages</h2>{said.map(h => <div key={h.chat} className="chatrow"><button onClick={() => jump(h.chat, h.message)} title={h.title}><span>{h.title}<small>{h.bit}</small></span></button></div>)}</section>}
        {!!st.chats.length && !rows.length && !said.length && (find.trim().length < 3 || hits.q === find.trim()) && <p className="hint">Nothing found for “{find.trim()}”.</p>}
        {!st.chats.length && <p className="hint">Everything you ask for will be listed here.</p>}
      </nav>
      <div className="foot">
        {NAV.filter(n => n[0] !== 'improve' || st.improve).map(([v, label, Icon]) => <button key={v} className={'nav' + (view === v ? ' on' : '')} aria-current={view === v ? 'page' : undefined} onClick={() => go(v)} title={label}><Icon size={18} /><span>{label}</span>{v === 'board' && !!st.home?.cards && <em className="count" aria-label={`${st.home.cards} waiting for you`}>{st.home.cards}</em>}{v === 'improve' && !!st.improve?.new && <em className="count" aria-label={`${st.improve.new} new`}>{st.improve.new}</em>}</button>)}
        <div className="status" ref={box}>
          <button className={'where' + (cloud ? ' cloud' : '')} onClick={() => go('settings')} title={`Chat: ${talk.model}. Browser: ${mine.model}.`}>
            {cloud ? <Cloud size={15} /> : <Laptop size={15} />}<span>{cloud ? `Uses ${cloud.label}` : spare ? `On this computer, backup ${spare.label}` : 'Runs on this computer'}</span></button>
          <button className="icon" aria-label="Change the look" aria-expanded={pick} title={`Look: ${look.label}`} onClick={() => setPick(!pick)}><Palette size={17} /></button>
          {pick && <div className="looks" role="group" aria-label="Look">{LOOKS.map(l => <button key={l.id} aria-pressed={l.id === look.id} className={l.id === look.id ? 'on' : ''} onClick={() => setLook(l)}><img src={l.small} alt="" width={102} height={52} />{l.label}</button>)}</div>}
        </div>
      </div>
    </aside>)
}
