import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity, ArrowDownRight, ArrowLeft, ArrowRight, BookOpen, ChartNoAxesCombined, CircleAlert,
  CircleCheck, ClipboardList, Clock3, Fingerprint, LayoutDashboard, ListFilter, LogOut, Menu, Plus,
  Search, ShieldCheck, Sparkles, Ticket, X,
} from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, query } from './api.js'
import './style.css'

const NAV = [
  ['/', 'Overview', LayoutDashboard], ['/tickets', 'Tickets', Ticket], ['/tickets/new', 'Create ticket', Plus],
  ['/review', 'Review queue', ShieldCheck, true], ['/knowledge', 'Knowledge base', BookOpen, true],
  ['/analytics', 'Analytics', ChartNoAxesCombined, true],
]
const LABEL = { open: 'Open', in_progress: 'In progress', awaiting_clarification: 'Awaiting clarification',
  escalated: 'Escalated', resolved: 'Resolved', historical_grounded: 'Historically grounded',
  tentative_ai: 'Tentative guidance', none: 'Evidence only', pending: 'Review required',
  reviewed: 'Reviewed', not_required: 'Review not required' }
const levels = ['low', 'medium', 'high']
const pct = (value) => value == null ? '—' : Math.round(100 * value) + '%'
const minutes = (value) => value == null ? '—' : value < 1
  ? (value > 0 && value < 1 / 60 ? '<1 sec' : Math.round(value * 60) + ' sec') : Number(value).toFixed(1) + ' min'
const timestamp = (value) => value ? new Date(value).toLocaleString() : '—'
const display = (value) => LABEL[value] || value || 'Unassigned'

function useRemote(loader, dependencies) {
  const [remote, setRemote] = useState({ loading: true })
  const [revision, refresh] = useState(0)
  useEffect(() => {
    let active = true
    setRemote({ loading: true })
    loader().then(data => active && setRemote({ data }))
      .catch(error => active && setRemote({ error }))
    return () => { active = false }
  }, [...dependencies, revision])
  return { ...remote, refresh: () => refresh(value => value + 1) }
}

function Link({ to, children, className, onNavigate }) {
  return <a href={to} className={className} onClick={event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return
    event.preventDefault()
    history.pushState({}, '', to)
    window.dispatchEvent(new PopStateEvent('popstate'))
    window.scrollTo(0, 0)
    onNavigate?.()
  }}>{children}</a>
}

function Brand() {
  return <div className="brand"><span className="brand-icon"><Activity size={20} /></span>
    <span>AURA<span className="accent">+</span><small>IT SERVICE DESK</small></span></div>
}

function Header({ label, title, description, children }) {
  return <div className="page-head"><div><div className="eyebrow">{label}</div><h1>{title}</h1>
    {description && <p>{description}</p>}</div>{children}</div>
}

function Badge({ value, color }) {
  const style = color || (['P1', 'escalated', 'failed'].includes(value) ? 'danger'
    : ['pending', 'P2', 'tentative_ai', 'awaiting_clarification'].includes(value) ? 'warn'
      : ['resolved', 'historical_grounded', 'reviewed'].includes(value) ? 'good' : 'neutral')
  return <span className={'badge ' + style}>{display(value)}</span>
}

function State({ remote, children }) {
  if (remote.loading) return <div className="empty" role="status">Loading…</div>
  if (remote.error) return <div className="notice danger" role="alert"><CircleAlert size={17} />
    {remote.error.message}<button className="ghost" onClick={remote.refresh}>Retry</button></div>
  return children(remote.data)
}

function Empty({ children }) { return <div className="empty">{children}</div> }

function SignIn({ onLogin }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try { await onLogin(values) } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  return <div className="login-screen">
    <div className="login-art"><Brand /><div className="login-copy"><div className="eyebrow"><i /> IT INCIDENT OPERATIONS</div>
      <h1>Resolve with<br /><em>evidence.</em></h1><p>Classify incidents, review historical matches and track confirmed resolutions in one workspace.</p></div>
      <div className="login-footer"><ShieldCheck size={17} /> Access for invited requesters and analysts</div>
    </div>
    <div className="login-main"><form className="login-form" onSubmit={submit}>
      <div className="icon-box"><Fingerprint size={24} /></div><h2>Sign in to AURA+</h2>
      <p className="muted">Use your invited service desk account.</p>
      {error && <p className="notice danger" role="alert">{error}</p>}
      <label>Email address<input name="email" type="email" autoComplete="username" placeholder="name@example.com" required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      <button className="primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'} <ArrowRight size={17} /></button>
    </form></div>
  </div>
}

function Chart({ title, rows, color }) {
  return <section className="panel chart"><h2>{title}</h2>{rows.length ? <>
    <div className="sr-only">{rows.map(row => row.name + ': ' + row.count).join(', ')}</div>
    <ResponsiveContainer width="100%" height={Math.max(164, rows.length * 36)}>
      <BarChart layout="vertical" data={rows} margin={{ right: 12 }}>
        <CartesianGrid stroke="#24313a" horizontal={false} />
        <XAxis type="number" stroke="#91a4ad" allowDecimals={false} fontSize={11} />
        <YAxis type="category" dataKey="name" width={116} stroke="#91a4ad" fontSize={11} />
        <Tooltip cursor={{fill:'#1d2c34'}} contentStyle={{background:'#142128',border:'1px solid #2b4047',borderRadius:8}} />
        <Bar dataKey="count" fill={color} radius={[0, 4, 4, 0]} barSize={17} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer></> : <Empty>No ticket data yet.</Empty>}</section>
}

function TicketTable({ rows }) {
  if (!rows.length) return <Empty>No tickets match this view.</Empty>
  return <div className="table-scroll"><table><thead><tr><th>Ticket</th><th>Category</th><th>Priority</th><th>Status</th><th>Created</th></tr></thead>
    <tbody>{rows.map(row => <tr key={row.id}><td><Link to={'/tickets/' + row.id}>{row.title}</Link></td>
      <td>{display(row.category)}</td><td><Badge value={row.priority} /></td><td><Badge value={row.status} /></td>
      <td className="muted">{new Date(row.created_at).toLocaleDateString()}</td></tr>)}</tbody></table></div>
}

function Overview({ client, analyst }) {
  const summary = useRemote(() => client('/analytics/overview'), [client])
  const mttr = useRemote(() => analyst ? client('/analytics/mttr') : Promise.resolve(null), [client, analyst])
  return <><Header label="WORKSPACE" title="Service desk overview" description="Track demand, historical matches and cases waiting for an analyst.">
    <Link className="primary" to="/tickets/new"><Plus size={17} /> New ticket</Link></Header>
    <State remote={summary}>{data => <>
      <div className="metrics">{[
        ['Total tickets', data.total, Ticket], ['Open tickets', data.open, ClipboardList],
        ['Pending review', data.needs_review, ShieldCheck], ['Resolved', data.resolved, CircleCheck],
        ['Critical open', data.critical, CircleAlert],
      ].map(([label, value, Icon]) => <div className="metric" key={label}><div><span>{label}</span><Icon size={18} /></div><strong>{value}</strong></div>)}</div>
      <div className="grid-two"><Chart title="Category distribution" rows={data.categories} color="#55cfaa" />
        <Chart title="Priority distribution" rows={data.priorities} color="#7d99e9" /></div>
      <div className="grid-two"><section className="panel"><h2>Historical matches</h2>
        <div className="stat-line"><span>Strong-match coverage</span><strong>{pct(data.match_coverage)}</strong></div>
        <div className="stat-line"><span>Historically grounded</span><strong>{data.sources.historical_grounded}</strong></div>
        <div className="stat-line"><span>Tentative guidance</span><strong>{data.sources.tentative_ai}</strong></div></section>
        {analyst && <State remote={mttr}>{value => <MTTR data={value} />}</State>}</div>
      <section className="panel"><div className="panel-heading"><h2>Recent tickets</h2>
        <Link to="/tickets" className="quiet">All tickets <ArrowRight size={15} /></Link></div><TicketTable rows={data.recent} /></section>
    </>}</State></>
}

function MTTR({ data }) {
  return <section className="panel"><h2>Mean time to resolution</h2>
    <div className="stat-line"><span>Manual · {data.manual.count} resolved</span><strong>{minutes(data.manual.mttr_minutes)}</strong></div>
    <div className="stat-line"><span>AI-assisted · {data.ai_assisted.count} resolved</span><strong>{minutes(data.ai_assisted.mttr_minutes)}</strong></div>
    <div className="stat-line"><span>Comparable improvement</span><strong>{data.improvement_percent == null ? 'Not available' : data.improvement_percent.toFixed(1) + '%'}</strong></div></section>
}

function Select({ label, name, values, value, onChange, empty = 'Any', defaultValue }) {
  return <label>{label}<select name={name} value={value} defaultValue={defaultValue} onChange={onChange}>
    {empty !== null && <option value="">{empty}</option>}{values.map(option => <option value={option} key={option}>{display(option)}</option>)}
  </select></label>
}

function Browse({ client, mode }) {
  const historyMode = mode === 'knowledge'
  const reviewMode = mode === 'review'
  const taxonomy = useRemote(() => client('/taxonomy'), [client])
  const [filters, setFilters] = useState({})
  const [cursor, setCursor] = useState('')
  const [category, setCategory] = useState('')
  const [filterOpen, showFilters] = useState(false)
  const result = useRemote(() => client((historyMode ? '/historical-tickets' : '/tickets') +
    query({ ...filters, cursor, review_required: reviewMode ? true : undefined })), [client, filters, cursor, mode])
  function filter(event) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    for (const field of ['date_from', 'date_to']) if (values[field]) values[field] = new Date(values[field]).toISOString()
    setFilters(values)
    setCursor('')
  }
  const name = historyMode ? 'Knowledge base' : reviewMode ? 'Human review queue' : 'Tickets'
  return <><Header label={historyMode ? 'REFERENCE' : 'OPERATIONS'} title={name} description={
    historyMode ? 'Search redacted, resolved historical incidents.' : reviewMode
      ? 'Inspect and decide cases waiting for mandatory analyst review.' : 'Find and manage incidents in your access scope.'}>
    {!historyMode && <Link className="primary" to="/tickets/new"><Plus size={17} /> New ticket</Link>}</Header>
    <section className="panel"><form onSubmit={filter}>
      <div className="search-row"><label className="search"><Search size={18} /><input name="q" aria-label="Search tickets" placeholder={historyMode ? 'Search historical cases…' : 'Search tickets…'} /></label>
        <button className="secondary" type="button" aria-expanded={filterOpen} onClick={() => showFilters(!filterOpen)}><ListFilter size={16} /> Filters</button>
        <button className="primary">Search</button></div>
      <div className="filters" hidden={!filterOpen}>
        <Select label="Category" name="category" values={Object.keys(taxonomy.data || {})} value={category} onChange={e => setCategory(e.target.value)} />
        <Select label="Subcategory" name="subcategory" key={category} values={category ? taxonomy.data?.[category] || []
          : [...new Set(Object.values(taxonomy.data || {}).flat())].sort()} />
        <Select label="Priority" name="priority" values={['P1', 'P2', 'P3', 'P4']} />
        <Select label="Status" name="status" values={historyMode ? ['resolved'] : ['open', 'in_progress', 'awaiting_clarification', 'escalated', 'resolved']} />
        <label>Application<input name="application" /></label><label>Environment<input name="environment" /></label>
        {!historyMode && <label>Assignment group<input name="assignment_group" /></label>}
        <label>From<input type="date" name="date_from" /></label><label>Before<input type="date" name="date_to" /></label>
      </div>
    </form><State remote={result}>{data => <>
      {historyMode ? <div className="history-list">{data.items.length ? data.items.map(row => <Link key={row.ticket_id}
        to={'/knowledge/' + encodeURIComponent(row.ticket_id)} className="history-item"><div><strong>{row.title}</strong>
        <div className="muted">{row.category || 'Unclassified'} · {row.application || 'Application unavailable'}</div></div><ArrowRight size={18} /></Link>)
        : <Empty>No historical records match this view.</Empty>}</div> : <TicketTable rows={data.items} />}
      {(data.next_cursor || cursor) && <div className="pagination">
        {cursor && <button className="secondary" onClick={() => setCursor('')}>First page</button>}
        {data.next_cursor && <button className="secondary" onClick={() => setCursor(data.next_cursor)}>Next page <ArrowRight size={15} /></button>}
      </div>}
    </>}</State></section></>
}

function NewTicket({ client, navigate }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const replay = useRef(null)
  async function submit(event) {
    event.preventDefault()
    const analyze = event.nativeEvent.submitter?.value !== 'manual'
    const values = Object.fromEntries(new FormData(event.currentTarget))
    const body = Object.fromEntries(Object.entries(values).filter(([, value]) => value.trim()))
    if (body.affected_users) body.affected_users = Number(body.affected_users)
    const snapshot = JSON.stringify(body)
    if (replay.current?.snapshot !== snapshot) replay.current = { snapshot, key: crypto.randomUUID() }
    setBusy(true); setError('')
    try {
      const ticket = await client('/tickets', { method: 'POST', key: replay.current.key, body })
      navigate('/tickets/' + ticket.id, analyze ? { startAnalysis: true } : {})
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  return <><Header label="INTAKE" title="Create ticket" description="Describe the issue as it appeared at submission." />
    <form className="panel ticket-form" onSubmit={submit}>
      <label>Ticket title <span className="muted">Optional</span><input name="title" maxLength={200} placeholder="e.g., Shared printer shows offline" /></label>
      <label>Description<textarea name="description" rows={5} maxLength={4000} required placeholder="What happened? Include visible symptoms and when the issue began." /></label>
      <div className="grid-two compact"><label>Application<input name="application" maxLength={120} /></label>
        <label>Environment<input name="environment" maxLength={120} /></label>
        <Select label="Impact" name="impact" values={levels} empty="Unknown" /><Select label="Urgency" name="urgency" values={levels} empty="Unknown" />
        <label>Affected users<input name="affected_users" type="number" min="0" max="10000000" /></label></div>
      <label>Diagnostic notes <span className="muted">Optional</span><textarea name="diagnostic_logs" rows={3} maxLength={8000}
        placeholder="Remove credentials and personal details before saving." /></label>
      {error && <p className="notice danger" role="alert">{error}</p>}
      <div className="actions"><button className="primary" disabled={busy} value="analyze"><Sparkles size={16} />{busy ? 'Saving…' : 'Submit and analyze'}</button>
        <button className="secondary" disabled={busy} value="manual">Save for manual handling</button></div></form></>
}

function Evidence({ evidence }) {
  if (!evidence.length) return <Empty>No historical candidates to display.</Empty>
  return <div className="evidence-list">{evidence.map(item => <details key={item.historical_ticket_id}>
    <summary><span><span className="muted">#{item.rank} · {item.historical_ticket_id}</span><strong>{item.title}</strong></span>
      <span className="score">{item.score.toFixed(4)} <Badge value={item.cited ? 'Cited' : item.qualifies ? 'Qualifies' : 'Weak'} color={item.qualifies ? 'good' : 'neutral'} /></span></summary>
    <div className="detail-content"><p>{item.description}</p>
      {item.root_cause && <p><strong>Historical root cause</strong><br />{item.root_cause}</p>}
      {item.excerpt && <blockquote>{item.excerpt}</blockquote>}{item.supporting_reason && <p>{item.supporting_reason}</p>}
      {!!item.resolution_steps?.length && <ul>{item.resolution_steps.map((step, i) => <li key={i}>{step}</li>)}</ul>}
      <Link className="quiet" to={'/knowledge/' + encodeURIComponent(item.historical_ticket_id)}>Read historical case <ArrowRight size={15} /></Link></div>
  </details>)}</div>
}

function AnalysisPanel({ data }) {
  if (!data || data.state === 'running') return <Empty>{data ? 'Analysis running…' : 'No completed analysis for this ticket.'}</Empty>
  return <><div className="grid-two">
    <section className="panel"><h2>AI classification</h2>{data.classification ? <>
      <div className="stat-line"><span>Predicted category</span><strong>{display(data.classification.category)}</strong></div>
      <div className="stat-line"><span>Predicted subcategory</span><strong>{display(data.classification.subcategory)}</strong></div>
      <div className="stat-line"><span>Confidence estimate</span><strong>{pct(data.classification.confidence)}</strong></div>
      <div className="stat-line"><span>Effective priority</span><Badge value={data.effective_priority} /></div>
      <p>{data.classification.reason}</p>{data.classification.missing_information.length > 0 && <ul>
        {data.classification.missing_information.map((message, i) => <li key={i}>{message}</li>)}</ul>}
      </> : <p className="muted">Classification unavailable. An analyst can classify manually.</p>}</section>
    <section className="panel"><div className="panel-heading"><h2>Recommendation</h2><Badge value={data.state === 'failed' ? 'failed' : data.source_type} /></div>
      {data.review_required && <p className="notice"><ShieldCheck size={17} />{display(data.review_status)}</p>}
      {data.reason_codes.length > 0 && <p className="muted">{data.reason_codes.map(code => code.replaceAll('_', ' ')).join(' · ')}</p>}
      {data.recommendation?.paths?.map((path, index) => <div className="recommendation" key={index}><strong>{path.title}</strong>
        <ol>{path.steps.map((step, i) => <li key={i}>{step}</li>)}</ol>
        {path.prerequisites && <p><strong>Prerequisites:</strong> {path.prerequisites}</p>}
        {path.risks && <p><strong>Risks:</strong> {path.risks}</p>}
        {path.historical_ticket_id && <p className="muted">Source: {path.historical_ticket_id}</p>}</div>)}
      {data.recommendation?.clarification?.map((message, index) => <p key={index}>{message}</p>)}
      {!data.recommendation && <p className="muted">An analyst can inspect available evidence and decide the next action.</p>}</section>
  </div><section className="panel"><div className="panel-heading"><h2>Historical candidates</h2>
    <span className="muted">Top-5 · threshold {data.threshold.toFixed(2)}</span></div><Evidence evidence={data.evidence} /></section></>
}

function AnalystControls({ client, ticket, analysis, onSaved }) {
  const taxonomy = useRemote(() => client('/taxonomy'), [client])
  const [category, setCategory] = useState(ticket.category || '')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  async function action(event, route, method, transform) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    const body = { ...Object.fromEntries(Object.entries(values).filter(([, value]) => value)), expected_version: ticket.version }
    transform?.(body)
    setBusy(true); setNotice('')
    try { await client(route, { method, body, key: crypto.randomUUID() }); onSaved() }
    catch (failure) { setNotice(failure.message) } finally { setBusy(false) }
  }
  const endpoint = '/tickets/' + ticket.id
  const completed = analysis?.state === 'completed'
  return <section className="panel"><h2>Analyst actions</h2>{notice && <p className="notice danger" role="alert">{notice}</p>}
    <div className="grid-two"><form onSubmit={event => action(event, endpoint + '/feedback', 'POST', body => {
      if (completed) body.analysis_id = analysis.id
    })}>
      <h3>Feedback and corrections</h3>
      {completed && <Select label="Rating" name="rating" values={['useful', 'incorrect', 'unresolved']} empty="Skip rating" />}
      <Select label="Correct category" name="corrected_category" values={Object.keys(taxonomy.data || {})} value={category}
        onChange={event => setCategory(event.target.value)} empty="Keep current" />
      <Select label="Correct subcategory" name="corrected_subcategory" key={category} values={taxonomy.data?.[category] || []}
        empty="Keep current" defaultValue={category === ticket.category ? ticket.subcategory || '' : ''} />
      <div className="grid-two compact"><Select label="Correct impact" name="corrected_impact" values={levels} empty="Keep current" />
        <Select label="Correct urgency" name="corrected_urgency" values={levels} empty="Keep current" /></div>
      <label>Comment<textarea name="comment" rows={2} maxLength={1000} /></label>
      {analysis?.review_status === 'pending' && <label className="checkbox"><input type="checkbox" name="review_outcome" value="reviewed" />
        Mark reviewed (include rationale)</label>}
      <button className="secondary" disabled={busy}>Save feedback</button>
    </form><div>
      <form onSubmit={event => action(event, endpoint + '/status', 'PATCH')}>
        <h3>Update status</h3>
        <Select label="New status" name="status" values={['in_progress', 'awaiting_clarification', 'escalated'].filter(status => status !== ticket.status)} empty={null} />
        <label>Reason<input name="reason" required maxLength={4000} /></label><button className="secondary" disabled={busy}>Save status</button>
      </form>
      <form onSubmit={event => action(event, endpoint + '/resolve', 'POST', body => {
        if (body.handling_method === 'ai_assisted') body.used_analysis_id = analysis.id
      })}><h3>Confirm actual resolution</h3>
        <label>What restored service?<textarea name="resolution_summary" rows={2} required maxLength={4000} /></label>
        <Select label="Handling method" name="handling_method" values={analysis?.review_status === 'reviewed' && analysis.recommendation
          ? ['manual', 'ai_assisted'] : ['manual']} empty={null} />
        <label>Controlled comparison group <span className="muted">Optional</span><input name="comparison_group_id" maxLength={120} /></label>
        <button className="primary" disabled={busy || analysis?.review_status === 'pending'}><CircleCheck size={16} /> Confirm resolution</button>
      </form>
    </div></div></section>
}

function TicketDetail({ client, id, analyst }) {
  const endpoint = '/tickets/' + id
  const ticket = useRemote(() => client(endpoint), [client, id])
  const analysis = useRemote(() => client(endpoint + '/analysis').catch(error => {
    if (error.status === 404) return null
    throw error
  }), [client, id])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [running, setRunning] = useState(false)
  const analysisKey = useRef(null)
  function refresh() { ticket.refresh(); analysis.refresh() }
  async function analyze() {
    const key = analysisKey.current || crypto.randomUUID()
    analysisKey.current = key
    setBusy(true); setError('')
    try {
      const result = await client(endpoint + '/analyze', { method: 'POST', body: {}, key })
      analysisKey.current = null
      setRunning(result.state === 'running')
      refresh()
    } catch (failure) {
      if (failure.status === 409) { analysisKey.current = null; setRunning(true); refresh() }
      setError(failure.message)
    } finally { setBusy(false) }
  }
  useEffect(() => {
    if (history.state?.startAnalysis) {
      history.replaceState({}, '', location.href)
      analyze()
    }
  }, [id])
  useEffect(() => {
    if (!running && analysis.data?.state !== 'running') return
    const timer = setTimeout(() => { setRunning(false); analysis.refresh(); ticket.refresh() }, 2000)
    return () => clearTimeout(timer)
  }, [running, analysis.data])
  return <State remote={ticket}>{data => <>
    <Link className="quiet back" to="/tickets"><ArrowLeft size={15} /> Tickets</Link>
    <Header label="INCIDENT DETAIL" title={data.title} description={'Ticket ' + data.id}>
      {data.status !== 'resolved' && <button disabled={busy || analysis.data?.state === 'running'} className="primary" onClick={analyze}>
        <Sparkles size={17} /> {busy ? 'Analyzing…' : analysis.data ? 'Run analysis again' : 'Run analysis'}</button>}</Header>
    {error && <div className="notice danger" role="alert">{error}</div>}
    <section className="panel"><div className="panel-heading"><h2>Submitted issue</h2><Badge value={data.status} /></div>
      <p className="preserve">{data.description}</p><div className="inline-meta"><span>{data.application || 'Application unspecified'}</span>
        <span>{data.environment || 'Environment unspecified'}</span><span>Created {timestamp(data.created_at)}</span></div>
      {data.diagnostic_logs && <details><summary>Submitted diagnostic notes</summary><pre>{data.diagnostic_logs}</pre></details>}
      {data.status === 'resolved' && <p className="notice"><CircleCheck size={17} />{data.resolution_summary} · {timestamp(data.resolved_at)}</p>}</section>
    <State remote={analysis}>{result => <AnalysisPanel data={result} />}</State>
    {analyst && data.status !== 'resolved' && !analysis.loading && <AnalystControls key={data.version}
      client={client} ticket={data} analysis={analysis.data} onSaved={refresh} />}
  </>}</State>
}

function Historical({ client, id }) {
  const remote = useRemote(() => client('/historical-tickets/' + encodeURIComponent(id)), [client, id])
  return <State remote={remote}>{data => <><Link className="quiet back" to="/knowledge"><ArrowLeft size={15} /> Knowledge base</Link>
    <Header label="HISTORICAL CASE" title={data.title} description={data.ticket_id}><Badge value={data.status} /></Header>
    <section className="panel"><h2>Issue</h2><p>{data.description}</p><div className="inline-meta">
      <span>{data.category || 'Unclassified'} / {data.subcategory || 'Unassigned'}</span><span>{data.application || 'Application unavailable'}</span>
      <span>{timestamp(data.created_at)}</span></div></section><section className="panel"><h2>Historical resolution</h2>
      <p>{data.root_cause || 'Root cause unavailable.'}</p><ol>{data.resolution_steps?.map((step, i) => <li key={i}>{step}</li>)}</ol>
      {data.diagnostics && <details><summary>Diagnostic evidence</summary><pre>{JSON.stringify(data.diagnostics, null, 2)}</pre></details>}
      {Object.entries(data.details || {}).filter(([name, value]) => name.endsWith('_logs') && value).map(([name, value]) =>
        <details key={name}><summary>{name.replaceAll('_', ' ')}</summary><pre>{JSON.stringify(value, null, 2)}</pre></details>)}</section>
  </>}</State>
}

function Analytics({ client }) {
  const overview = useRemote(() => client('/analytics/overview'), [client])
  const [cohort, setCohort] = useState('')
  const mttr = useRemote(() => client('/analytics/mttr' + query({ comparison_group_id: cohort })), [client, cohort])
  const runs = useRemote(() => client('/evaluation/results'), [client])
  return <><Header label="MEASUREMENT" title="Analytics and evaluation" description="Review recorded outcomes and controlled comparisons." />
    <div className="grid-two"><div><form className="search-row" onSubmit={event => {
      event.preventDefault(); setCohort(new FormData(event.currentTarget).get('cohort').trim())
    }}><label className="search"><input name="cohort" aria-label="Comparison group" placeholder="Controlled comparison group" /></label>
      <button className="secondary">Compare</button></form><State remote={mttr}>{data => <MTTR data={data} />}</State></div>
      <State remote={overview}>{data => <section className="panel"><h2>Review outcomes</h2>
        <div className="stat-line"><span>Human review rate</span><strong>{pct(data.review_rate)}</strong></div>
        <div className="stat-line"><span>Mean recommendation latency</span><strong>{data.recommendation_latency_ms == null
          ? 'Not available' : (data.recommendation_latency_ms / 1000).toFixed(2) + ' s'}</strong></div>
        {['useful', 'incorrect', 'unresolved'].map(rating => <div className="stat-line" key={rating}><span>{rating}</span>
          <strong>{data.feedback_distribution[rating] || 0}</strong></div>)}</section>}</State></div>
    <section className="panel"><h2>Recorded AI evaluations</h2><State remote={runs}>{data => data.runs.length ?
      data.runs.map(run => <details key={run.id}><summary>{run.protocol_version} · {timestamp(run.evaluated_at)}</summary>
        <pre>{JSON.stringify(run.summary, null, 2)}</pre></details>) : <Empty>No recorded evaluation results yet.</Empty>}</State></section></>
}

function App() {
  const [locationPath, setLocationPath] = useState(location.pathname)
  const [token, setToken] = useState(sessionStorage.getItem('aura.session') || '')
  const [mobile, setMobile] = useState(false)
  const client = React.useCallback((path, options) => api(path, { ...options, token }).catch(error => {
    if (error.status === 401) { sessionStorage.removeItem('aura.session'); setToken('') }
    throw error
  }), [token])
  const session = useRemote(() => token ? client('/session') : Promise.resolve(null), [token, client])
  useEffect(() => {
    const change = () => { setLocationPath(location.pathname); setMobile(false) }
    window.addEventListener('popstate', change)
    return () => window.removeEventListener('popstate', change)
  }, [])
  function navigate(path, state = {}) {
    history.pushState(state, '', path)
    window.dispatchEvent(new PopStateEvent('popstate'))
    window.scrollTo(0, 0)
  }
  if (!token) return <SignIn onLogin={async values => {
    const response = await api('/auth/login', { method: 'POST', body: values })
    sessionStorage.setItem('aura.session', response.access_token)
    setToken(response.access_token)
  }} />
  return <State remote={session}>{user => {
    if (!user) return <Empty>Opening workspace…</Empty>
    const analyst = user.role === 'analyst'
    const segments = locationPath.split('/').filter(Boolean)
    let page
    if (locationPath === '/') page = <Overview client={client} analyst={analyst} />
    else if (locationPath === '/tickets/new') page = <NewTicket client={client} navigate={navigate} />
    else if (locationPath === '/tickets') page = <Browse key="tickets" client={client} mode="tickets" />
    else if (segments[0] === 'tickets' && segments.length === 2) page = <TicketDetail key={segments[1]} client={client} id={segments[1]} analyst={analyst} />
    else if (analyst && locationPath === '/review') page = <Browse key="review" client={client} mode="review" />
    else if (analyst && locationPath === '/knowledge') page = <Browse key="knowledge" client={client} mode="knowledge" />
    else if (analyst && segments[0] === 'knowledge' && segments.length === 2) page = <Historical key={segments[1]} client={client} id={decodeURIComponent(segments[1])} />
    else if (analyst && locationPath === '/analytics') page = <Analytics client={client} />
    else page = <Empty>This page is unavailable for your session.</Empty>
    return <div className="workspace"><aside className={mobile ? 'sidebar shown' : 'sidebar'}><Brand />
      <nav aria-label="Workspace">{NAV.filter(([, , , restricted]) => !restricted || analyst).map(([target, label, Icon]) =>
        <Link key={target} to={target} className={target === locationPath ? 'nav-link selected' : 'nav-link'}><Icon size={18} /> {label}</Link>)}</nav>
      <div className="account"><div className="avatar">{analyst ? 'A' : 'R'}</div><div><strong>{analyst ? 'Analyst' : 'Requester'}</strong>
        <small>{user.assignment_group || 'Service desk'}</small></div><button className="icon-button" aria-label="Sign out" onClick={() => {
          sessionStorage.removeItem('aura.session'); setToken('')
        }}><LogOut size={17} /></button></div>
    </aside><div className="workspace-body"><div className="topbar"><button className="icon-button mobile-toggle" aria-label="Toggle navigation"
      onClick={() => setMobile(!mobile)}>{mobile ? <X size={20} /> : <Menu size={20} />}</button>
      <span>Incident operations</span><span className="topbar-note"><ArrowDownRight size={16} /> Service desk</span></div>
      <main>{page}</main></div></div>
  }}</State>
}

createRoot(document.getElementById('root')).render(<App />)
