import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from 'react'
import { Activity, ArrowUp, Bot, Check, ChevronDown, CircleHelp, Command, Copy, Database, FolderGit2, KeyRound, LockKeyhole, Menu, MessageCircle, MessageSquarePlus, Moon, MoreHorizontal, Plus, Search, Settings2, ShieldCheck, Sparkles, Sun, Trash2, UsersRound, Workflow, X } from 'lucide-react'

type Reply = { answer: string; data?: Record<string, unknown>[]; error?: boolean; suggestions?: string[]; truncated?: boolean }
type Message = { role: 'user' | 'assistant'; text: string; data?: Record<string, unknown>[]; error?: boolean; time: string }
type Chat = { id: string; title: string; messages: Message[]; updated: number }

const capabilities = [
  { label: 'Projects', icon: FolderGit2, prompt: 'List my Azure DevOps projects' },
  { label: 'Permissions', icon: UsersRound, prompt: 'Show project permissions' },
  { label: 'Repository policies', icon: ShieldCheck, prompt: 'Show repository policies' },
  { label: 'Pipelines', icon: Workflow, prompt: 'Show recent pipeline runs' },
]
const now = () => new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
const freshChat = (): Chat => ({ id: crypto.randomUUID(), title: 'New chat', messages: [], updated: Date.now() })

export default function App() {
  const [apiBase] = useState(window.ADO_MCP_CONFIG?.apiBaseUrl ?? import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000')
  const [organization, setOrganization] = useState('ab-org')
  const [project, setProject] = useState('')
  const [mode, setMode] = useState<'pat' | 'bearer'>('pat')
  const [pat, setPat] = useState('')
  const [bearerToken, setBearerToken] = useState('')
  const [chats, setChats] = useState<Chat[]>([freshChat()])
  const [activeId, setActiveId] = useState('')
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [health, setHealth] = useState<'checking' | 'online' | 'offline'>('checking')
  const [showSettings, setShowSettings] = useState(false)
  const [showSidebar, setShowSidebar] = useState(true)
  const [theme, setTheme] = useState<'light' | 'dark'>(() => window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
  const [search, setSearch] = useState('')
  const [copied, setCopied] = useState<string | null>(null)
  const scrollRef = useRef<HTMLDivElement>(null)
  const composerRef = useRef<HTMLTextAreaElement>(null)
  const activeChat = chats.find(chat => chat.id === activeId) ?? chats[0]
  const messages = activeChat?.messages ?? []

  useEffect(() => { if (!activeId && chats[0]) setActiveId(chats[0].id) }, [activeId, chats])
  useEffect(() => { document.documentElement.dataset.theme = theme }, [theme])
  useEffect(() => {
    let alive = true
    fetch(`${apiBase.replace(/\/$/, '')}/api/health`).then(r => { if (!r.ok) throw new Error(); return r.json() })
      .then(() => { if (alive) setHealth('online') }).catch(() => { if (alive) setHealth('offline') })
    return () => { alive = false }
  }, [apiBase])
  useEffect(() => { scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' }) }, [messages, busy])

  function createChat() {
    const chat = freshChat()
    setChats(current => [chat, ...current])
    setActiveId(chat.id)
    setDraft('')
    composerRef.current?.focus()
    if (window.innerWidth < 760) setShowSidebar(false)
  }

  function updateChat(chatId: string, updater: (chat: Chat) => Chat) {
    setChats(current => current.map(chat => chat.id === chatId ? updater(chat) : chat))
  }

  async function send(event?: FormEvent, text = draft) {
    event?.preventDefault()
    const prompt = text.trim()
    if (!prompt || busy || !activeChat) return
    const chatId = activeChat.id
    const userMessage: Message = { role: 'user', text: prompt, time: now() }
    updateChat(chatId, chat => ({ ...chat, title: chat.messages.length ? chat.title : prompt.slice(0, 42), messages: [...chat.messages, userMessage], updated: Date.now() }))
    setDraft('')
    if (composerRef.current) composerRef.current.style.height = 'auto'
    setBusy(true)
    try {
      if (!organization.trim()) throw new Error('Add your Azure DevOps organization in Connection settings first.')
      if (mode === 'pat' && !pat) { setShowSettings(true); throw new Error('Add your Azure DevOps PAT in Connection settings to run this query.') }
      if (mode === 'bearer' && !bearerToken) { setShowSettings(true); throw new Error('Add your Azure DevOps OAuth token in Connection settings to run this query.') }
      const headers: Record<string, string> = { 'Content-Type': 'application/json' }
      if (mode === 'bearer') headers.Authorization = `Bearer ${bearerToken}`
      const response = await fetch(`${apiBase.replace(/\/$/, '')}/api/chat`, {
        method: 'POST', headers,
        body: JSON.stringify({ prompt, organization, project: project || null, auth: { mode, ...(mode === 'pat' ? { pat } : {}) } }),
      })
      const result = await response.json() as Reply
      if (!response.ok) throw new Error(result.answer || `Request failed (${response.status})`)
      updateChat(chatId, chat => ({ ...chat, messages: [...chat.messages, { role: 'assistant', text: result.answer, data: result.data, error: result.error, time: now() }], updated: Date.now() }))
    } catch (err) {
      updateChat(chatId, chat => ({ ...chat, messages: [...chat.messages, { role: 'assistant', text: err instanceof Error ? err.message : 'Something went wrong.', error: true, time: now() }], updated: Date.now() }))
    } finally { setBusy(false); setPat(''); setBearerToken('') }
  }

  function keyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void send() }
  }

  async function copyMessage(message: Message, key: string) {
    await navigator.clipboard?.writeText(message.text)
    setCopied(key)
    window.setTimeout(() => setCopied(null), 1600)
  }

  const visibleChats = chats.filter(chat => chat.title.toLowerCase().includes(search.toLowerCase()))

  return <div className="app-frame">
    {showSidebar && <>
      <button className="sidebar-backdrop" aria-label="Close sidebar" onClick={() => setShowSidebar(false)} />
      <aside className="chat-sidebar">
        <div className="sidebar-brand"><div className="brand-symbol"><Command size={18} /></div><span>AChat</span><button className="sidebar-icon mobile-close" aria-label="Close sidebar" onClick={() => setShowSidebar(false)}><X size={18} /></button></div>
        <div className="sidebar-actions"><button className="new-chat" onClick={createChat}><MessageSquarePlus size={17} /><span>New chat</span><kbd>⌘ K</kbd></button><label className="chat-search"><Search size={16} /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search chats" /><kbd>⌘ F</kbd></label></div>
        <div className="history-list">
          <div className="history-heading">RECENT <button className="sidebar-icon" title="More chat options"><MoreHorizontal size={17} /></button></div>
          {visibleChats.map(chat => <div className={`history-row ${chat.id === activeId ? 'selected' : ''}`} key={chat.id}>
            <button className="history-select" onClick={() => { setActiveId(chat.id); if (window.innerWidth < 760) setShowSidebar(false) }}><MessageCircle size={15} /><span>{chat.title}</span></button>
            {chat.id === activeId && <button className="history-delete" title="Delete chat" aria-label="Delete chat" onClick={() => { const remaining = chats.filter(item => item.id !== chat.id); const next = remaining.length ? remaining : [freshChat()]; setChats(next); setActiveId(next[0].id) }}><Trash2 size={14} /></button>}
          </div>)}
          {!visibleChats.length && <div className="empty-search">No matching chats</div>}
        </div>
        <div className="sidebar-bottom"><button className="account-button" onClick={() => setShowSettings(true)}><span className="account-avatar">A</span><span className="account-label"><strong>Azure DevOps</strong><small>{organization || 'Set organization'}</small></span><MoreHorizontal size={17} /></button></div>
      </aside>
    </>}

    <main className="chat-main">
      <header className="chat-topbar">
        <div className="topbar-left"><button className="top-icon" aria-label="Toggle sidebar" onClick={() => setShowSidebar(!showSidebar)}><Menu size={19} /></button><div className="top-divider" /><button className="agent-switch" onClick={() => setShowSettings(true)}><span className="agent-mark"><Bot size={16} /></span><span><strong>DevOps Agent</strong><small>Azure DevOps · Read only</small></span><ChevronDown size={15} /></button></div>
        <div className="topbar-right"><span className={`connection-state ${health}`}><i />{health === 'online' ? 'Connected' : health === 'offline' ? 'Offline' : 'Connecting'}</span><button className="top-icon" aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}>{theme === 'light' ? <Moon size={17} /> : <Sun size={17} />}</button><button className="top-icon" aria-label="Connection settings" onClick={() => setShowSettings(true)}><Settings2 size={18} /></button><button className="top-icon help-button" aria-label="Help"><CircleHelp size={17} /></button></div>
      </header>

      <section className="conversation" ref={scrollRef}>
        {messages.length === 0 ? <div className="welcome-screen">
          <div className="welcome-orbit"><div className="welcome-logo"><Command size={29} /></div><span className="orbit-dot dot-one" /><span className="orbit-dot dot-two" /><span className="orbit-dot dot-three" /></div>
          <div className="welcome-kicker"><Sparkles size={14} /> YOUR DEVOPS COPILOT</div>
          <h1>What can I help<br /><span>you with today?</span></h1>
          <p>Explore your Azure DevOps projects, delivery health, and access with answers grounded in live project data.</p>
          <div className="prompt-grid">{capabilities.map(item => <button className="prompt-card" key={item.label} onClick={() => void send(undefined, item.prompt)}><span className="prompt-icon"><item.icon size={17} /></span><span className="prompt-label">{item.label}<small>{item.prompt}</small></span><ArrowUpRightIcon /></button>)}</div>
          <div className="welcome-security"><LockKeyhole size={13} /> Read-only ADO access <span>·</span> PAT clears after each request</div>
        </div> : <div className="message-thread">
          <div className="thread-title"><span className="thread-date">TODAY</span><button className="top-icon" title="New chat" onClick={createChat}><Plus size={17} /></button></div>
          {messages.map((message, index) => <article className={`message-block ${message.role}`} key={`${activeId}-${index}`}>
            {message.role === 'user' ? <div className="user-message">{message.text}</div> : <>
              <div className="assistant-heading"><span className="assistant-avatar"><Command size={14} /></span><strong>DevOps Agent</strong><span className="message-time">{message.time}</span></div>
              <div className={`assistant-response ${message.error ? 'response-error' : ''}`}><MarkdownText text={message.text} /></div>
              {message.data && message.data.length > 0 && <DataTable rows={message.data} />}
              <div className="message-toolbar"><button title="Copy response" onClick={() => void copyMessage(message, `${activeId}-${index}`)}>{copied === `${activeId}-${index}` ? <Check size={15} /> : <Copy size={15} />}{copied === `${activeId}-${index}` && <span>Copied</span>}</button><button title="Helpful" aria-label="Helpful"><Check size={15} /></button><button title="More response actions" aria-label="More response actions"><MoreHorizontal size={16} /></button><span>{message.time}</span></div>
            </>}
          </article>)}
          {busy && <article className="message-block assistant"><div className="assistant-heading"><span className="assistant-avatar"><Command size={14} /></span><strong>DevOps Agent</strong><span className="working-label"><i /> Reading your project</span></div><div className="thinking-skeleton"><span /><span /><span /></div></article>}
        </div>}
      </section>

      <footer className="composer-dock">
        <form className="composer-card" onSubmit={event => void send(event)}>
          <textarea ref={composerRef} value={draft} onChange={event => { setDraft(event.target.value); event.target.style.height = 'auto'; event.target.style.height = `${Math.min(event.target.scrollHeight, 180)}px` }} onKeyDown={keyDown} placeholder="Message DevOps Agent" rows={1} />
          <div className="composer-controls"><div className="composer-left"><button type="button" className="composer-plus" title="Add context" onClick={() => setShowSettings(true)}><Plus size={19} /></button><span className="composer-divider" /><button type="button" className="mode-chip" onClick={() => setShowSettings(true)}><Bot size={14} /> DevOps Agent <ChevronDown size={13} /></button><button type="button" className="context-chip" onClick={() => setShowSettings(true)}><LockKeyhole size={12} /> ADO connection</button></div><div className="composer-right"><span className="enter-hint">↵ Send · ⇧↵ New line</span><button className="send-button" disabled={!draft.trim() || busy} aria-label="Send message">{busy ? <span className="send-spinner" /> : <ArrowUp size={18} />}</button></div></div>
        </form>
        <div className="composer-footnote">AChat can make mistakes. Check critical access and deployment decisions against Azure DevOps.</div>
      </footer>
    </main>

    {showSettings && <>
      <button className="settings-backdrop" aria-label="Close connection settings" onClick={() => setShowSettings(false)} />
      <aside className="settings-drawer">
        <div className="drawer-header"><div><div className="drawer-overline">AGENT SETTINGS</div><h2>Connect to Azure DevOps</h2></div><button className="drawer-close" aria-label="Close settings" onClick={() => setShowSettings(false)}><X size={18} /></button></div>
        <div className="drawer-status"><span className={`status-orb ${health}`}><i /></span><div><strong>{health === 'online' ? 'Agent is ready' : health === 'offline' ? 'Agent is unavailable' : 'Checking connection'}</strong><small>{health === 'online' ? 'The API is responding' : apiBase || 'Same origin · /api'}</small></div><Activity size={16} /></div>
        <div className="drawer-section"><div className="drawer-section-title">AZURE DEVOPS</div>
          <label className="setting-label" htmlFor="organization">Organization</label><div className="setting-input has-prefix"><span>dev.azure.com/</span><input id="organization" value={organization} onChange={event => setOrganization(event.target.value)} placeholder="your-org" /></div>
          <label className="setting-label" htmlFor="project">Project <em>optional</em></label><input id="project" className="setting-input" value={project} onChange={event => setProject(event.target.value)} placeholder="All projects" />
        </div>
        <div className="drawer-section"><div className="drawer-section-title">CREDENTIALS</div><p className="drawer-copy">Use a personal access token with only the read scopes needed for your query.</p>
          <div className="credential-tabs"><button className={mode === 'pat' ? 'active' : ''} onClick={() => setMode('pat')}><KeyRound size={14} /> PAT</button><button className={mode === 'bearer' ? 'active' : ''} onClick={() => setMode('bearer')}><ShieldCheck size={14} /> OAuth</button></div>
          {mode === 'pat' ? <><label className="setting-label" htmlFor="pat">Personal access token</label><input id="pat" className="setting-input" type="password" autoComplete="off" value={pat} onChange={event => setPat(event.target.value)} placeholder="Paste PAT for your next message" /></> : <><label className="setting-label" htmlFor="bearer-token">OAuth access token</label><input id="bearer-token" className="setting-input" type="password" autoComplete="off" value={bearerToken} onChange={event => setBearerToken(event.target.value)} placeholder="Paste token for your next message" /></>}
          <div className="secure-note"><LockKeyhole size={14} /><span>Kept in memory only and cleared after the request. Never saved in browser storage.</span></div>
        </div>
        <div className="drawer-section"><div className="drawer-section-title">WHAT THIS AGENT CAN DO</div><div className="capability-list">{capabilities.map((item, i) => <div key={item.label}><span className="cap-count">0{i + 1}</span><item.icon size={15} /><span>{item.label}</span><Check size={14} /></div>)}</div></div>
        <div className="drawer-bottom"><span className="read-only-dot" /> Read-only agent <span>·</span> credentials clear automatically</div>
      </aside>
    </>}
  </div>
}

function ArrowUpRightIcon() { return <span className="prompt-arrow">↗</span> }

function MarkdownText({ text }: { text: string }) {
  const lines = text.split('\n')
  const blocks: ReactNode[] = []
  let code: string[] = []
  let inCode = false
  lines.forEach((line, i) => {
    if (line.trim().startsWith('```')) {
      if (inCode) { blocks.push(<pre className="response-code" key={`code-${i}`}><code>{code.join('\n')}</code></pre>); code = [] }
      inCode = !inCode
      return
    }
    if (inCode) { code.push(line); return }
    if (!line.trim()) return
    const heading = line.match(/^(#{1,3})\s+(.+)/)
    const bullet = line.match(/^\s*[-*]\s+(.+)/)
    const ordered = line.match(/^\s*\d+[.)]\s+(.+)/)
    if (heading) blocks.push(<h3 key={`h-${i}`}>{inlineMarkdown(heading[2])}</h3>)
    else if (bullet) blocks.push(<div className="response-list-item" key={`b-${i}`}><span>•</span><p>{inlineMarkdown(bullet[1])}</p></div>)
    else if (ordered) blocks.push(<div className="response-list-item ordered" key={`o-${i}`}><span>{line.match(/^\s*(\d+)/)?.[1]}.</span><p>{inlineMarkdown(ordered[1])}</p></div>)
    else blocks.push(<p key={`p-${i}`}>{inlineMarkdown(line)}</p>)
  })
  if (inCode && code.length) blocks.push(<pre className="response-code" key="code-last"><code>{code.join('\n')}</code></pre>)
  return <div className="markdown-body">{blocks}</div>
}

function inlineMarkdown(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g).filter(Boolean).map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) return <strong key={i}>{part.slice(2, -2)}</strong>
    if (part.startsWith('`') && part.endsWith('`')) return <code key={i}>{part.slice(1, -1)}</code>
    if (part.startsWith('*') && part.endsWith('*')) return <em key={i}>{part.slice(1, -1)}</em>
    return <span key={i}>{part}</span>
  })
}

function DataTable({ rows }: { rows: Record<string, unknown>[] }) {
  const columns = Object.keys(rows[0] ?? {}).slice(0, 5)
  return <div className="result-panel"><div className="result-heading"><div><span className="result-icon"><Database size={15} /></span><span><strong>Azure DevOps results</strong><small>Live data from your organization</small></span></div><span className="result-count">{rows.length} {rows.length === 1 ? 'record' : 'records'}</span></div><div className="result-scroll"><table><thead><tr>{columns.map(key => <th key={key}>{key.replace(/([A-Z])/g, ' $1')}</th>)}</tr></thead><tbody>{rows.slice(0, 30).map((row, i) => <tr key={i}>{columns.map(key => <td key={key}>{typeof row[key] === 'object' ? JSON.stringify(row[key]) : String(row[key] ?? '—')}</td>)}</tr>)}</tbody></table></div>{rows.length > 30 && <div className="result-more">Showing 30 of {rows.length} records</div>}</div>
}
