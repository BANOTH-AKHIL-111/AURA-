import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity, ArrowLeft, ArrowRight, CircleAlert,
  CircleCheck, ClipboardList, LayoutDashboard, Menu, Plus,
  Search, ShieldCheck, Sparkles, Ticket, X,
} from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, query } from './api.js'
import './style.css'

const NAV = [
  ['/', 'Dashboard', LayoutDashboard], ['/tickets/new', 'Create Ticket', Plus],
  ['/tickets', 'Tickets', Ticket], ['/review', 'Human Review', ShieldCheck, true],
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

function Link({ to, children, className, state = {}, ariaLabel, current }) {
  return <a href={to} className={className} aria-label={ariaLabel} aria-current={current ? "page" : undefined} onClick={event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return
    event.preventDefault()
    history.pushState(state, '', to)
    window.dispatchEvent(new PopStateEvent('popstate'))
    window.scrollTo(0, 0)
  }}>{children}</a>
}

function Brand() {
  return <div className="brand"><span className="brand-icon"><Activity size={20} /></span>
    <span>AURA<span className="accent">+</span><small>IT SERVICE DESK</small></span></div>
}

function Header({ label, title, description, children }) {
  return <div className="page-head"><div>{label && <div className="eyebrow">{label}</div>}<h1>{title}</h1>
    {description && <p>{description}</p>}</div>{children}</div>
}

function Badge({ value, color }) {
  const style = color || (['P1', 'escalated', 'failed'].includes(value) ? 'danger'
    : ['pending', 'P2', 'tentative_ai', 'awaiting_clarification'].includes(value) ? 'warn'
      : ['resolved', 'historical_grounded', 'reviewed'].includes(value) ? 'good' : 'neutral')
  return <span className={'badge ' + style}>{display(value)}</span>
}

function friendlyError(error, fallback) {
  if (error.status === 429) return 'The service is busy. Please wait a moment and retry.'
  if (error.status === 409) return 'The ticket changed or analysis is in progress. Refresh and try again.'
  if (error.status === 422 || error.status === 403) return error.message
  return fallback
}

function State({ remote, children, message = 'Unable to load this information. Please retry.' }) {
  if (remote.loading) return <div className="empty" role="status">Loading…</div>
  if (remote.error) return <div className="notice danger" role="alert"><CircleAlert size={17} />
    {friendlyError(remote.error, message)}<button className="ghost" onClick={remote.refresh}>Retry</button></div>
  return children(remote.data)
}

function Empty({ children }) { return <div className="empty">{children}</div> }

function Chart({ title, rows, color }) {
  return <section className="panel chart"><h2>{title}</h2>{rows.length ? <>
    <div className="sr-only">{rows.map(row => row.name + ': ' + row.count).join(', ')}</div>
    <ResponsiveContainer width="100%" height={Math.max(125, rows.length * 23)}>
      <BarChart layout="vertical" data={rows} margin={{ right: 12 }}>
        <CartesianGrid stroke="#24313a" horizontal={false} />
        <XAxis type="number" stroke="#91a4ad" allowDecimals={false} fontSize={11} />
        <YAxis type="category" dataKey="name" width={116} stroke="#91a4ad" fontSize={11} />
        <Tooltip cursor={{fill:'#1d2c34'}} contentStyle={{background:'#142128',border:'1px solid #2b4047',borderRadius:8}} />
        <Bar dataKey="count" fill={color} radius={[0, 4, 4, 0]} barSize={13} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer></> : <Empty>No ticket data yet.</Empty>}</section>
}

function TicketTable({ rows, recent = false, review = false }) {
  if (!rows.length) return <Empty>{review ? 'No tickets are waiting for human review.' : 'No tickets match this view.'}</Empty>
  return <div className="table-scroll"><table className="ticket-table">
    <thead><tr><th>Ticket ID</th><th>Issue</th><th>{review ? 'Predicted category' : 'Category'}</th><th>Priority</th>
      {review && <><th>Highest match</th><th>Review reason</th><th>Tentative recommendation</th></>}
      <th>Status</th>{!recent && !review && <th>Created</th>}<th>Action</th></tr></thead>
    <tbody>{rows.map(row => {
      const details = row.review_summary
      return <tr key={row.id}>
        <td data-label="Ticket ID"><code title={row.id}>{row.id.slice(0, 8)}</code></td>
        <td data-label="Issue" className="issue-cell">{row.issue_excerpt || row.title}</td>
        <td data-label={review ? 'Predicted category' : 'Category'}>{display(review ? details?.category : row.category)}</td>
        <td data-label="Priority"><Badge value={row.priority} /></td>
        {review && <><td data-label="Highest match">{details?.highest_similarity?.toFixed(4) ?? 'Not available'}</td>
          <td data-label="Review reason">{reviewMessage(details?.reason_codes)}</td>
          <td data-label="Tentative recommendation" className="issue-cell">{details?.tentative || 'Not available'}</td></>}
        <td data-label="Status"><Badge value={row.status} /></td>
        {!recent && !review && <td data-label="Created">{new Date(row.created_at).toLocaleDateString()}</td>}
        <td data-label="Action"><Link className="secondary table-action" to={'/tickets/' + row.id}
          state={review ? { fromReview: true } : undefined} ariaLabel={'View ticket ' + row.id}>View</Link></td>
      </tr>
    })}</tbody></table></div>
}

function Overview({ client, analyst }) {
  const summary = useRemote(() => client('/analytics/overview'), [client])
  const mttr = useRemote(() => analyst ? client('/analytics/mttr') : Promise.resolve(null), [client, analyst])
  return <><Header title="Dashboard">
    <Link className="primary" to="/tickets/new"><Plus size={17} /> Create ticket</Link></Header>
    <State remote={summary}>{data => <>
      <div className="metrics">{[
        ['Total Tickets', data.total, Ticket], ['Open Tickets', data.open, ClipboardList],
        ['Resolved Tickets', data.resolved, CircleCheck], ['Pending Human Review', data.needs_review, ShieldCheck],
      ].map(([label, value, Icon]) => <div className="metric" key={label}><div><span>{label}</span><Icon size={18} /></div>
        <strong>{value}</strong></div>)}</div>
      <div className="dashboard-charts">
        <Chart title="Category Distribution" rows={data.categories} color="#55cfaa" />
        <Chart title="Priority Distribution" rows={data.priorities} color="#7d99e9" />
        {analyst ? <State remote={mttr}>{value => <MTTR data={value} />}</State>
          : <section className="panel"><h2>Manual vs AI-Assisted MTTR</h2><Empty>Not Available</Empty></section>}
      </div>
      <section className="panel history-summary"><h2>Historical matches</h2>
        <div><span>Historically grounded <strong>{data.sources.historical_grounded}</strong></span>
          <span>Tentative AI <strong>{data.sources.tentative_ai}</strong></span>
          {data.match_coverage != null && <span>Match coverage <strong>{pct(data.match_coverage)}</strong></span>}</div>
      </section>
      <section className="panel"><div className="panel-heading"><h2>Recent Tickets</h2>
        <Link className="quiet" to="/tickets">All tickets <ArrowRight size={15} /></Link></div>
        <TicketTable rows={data.recent} recent /></section>
    </>}</State></>
}

function MTTR({ data }) {
  const rows = [['Manual', data.manual], ['AI-assisted', data.ai_assisted]]
  const measured = rows.filter(([, result]) => result.mttr_minutes != null)
  const comparable = data.improvement_percent != null
  return <section className="panel chart"><h2>Manual vs AI-Assisted MTTR</h2>
    {measured.length > 0 && <ResponsiveContainer width="100%" height={106}>
      <BarChart data={measured.map(([name, result]) => ({ name, minutes: result.mttr_minutes }))}
        layout="vertical" margin={{ right: 10 }}>
        <XAxis type="number" tick={{ fontSize: 11, fill: '#a1b3ba' }} unit=" min" />
        <YAxis type="category" dataKey="name" width={77} tick={{ fontSize: 11, fill: '#a1b3ba' }} />
        <Bar dataKey="minutes" fill="#55cfaa" barSize={13} isAnimationActive={false} />
      </BarChart></ResponsiveContainer>}
    {rows.map(([name, result]) => <div key={name} className="stat-line"><span>{name} ? {result.count} resolved</span>
      <strong>{result.mttr_minutes == null ? 'Not Available' : minutes(result.mttr_minutes)}</strong></div>)}
    <div className="stat-line"><span>Comparable improvement</span>
      <strong>{comparable ? data.improvement_percent.toFixed(1) + '%' : 'Not Available'}</strong></div></section>
}

function Select({ label, name, values, value, onChange, empty = 'Any', defaultValue }) {
  return <label>{label}<select name={name} value={value} defaultValue={defaultValue} onChange={onChange}>
    {empty !== null && <option value="">{empty}</option>}{values.map(option => <option value={option} key={option}>{display(option)}</option>)}
  </select></label>
}

function Browse({ client, mode }) {
  const review = mode === 'review'
  const taxonomy = useRemote(() => client('/taxonomy'), [client])
  const [filters, setFilters] = useState({})
  const [cursor, setCursor] = useState('')
  const result = useRemote(() => client('/tickets' +
    query({ ...filters, cursor, review_required: review ? true : undefined })), [client, filters, cursor, review])
  function filter(event) {
    event.preventDefault()
    setFilters(Object.fromEntries(new FormData(event.currentTarget)))
    setCursor('')
  }
  return <><Header title={review ? 'Human Review' : 'Tickets'}
    description={review ? 'Tickets waiting for an analyst decision.' : undefined}>
    {!review && <Link className="primary" to="/tickets/new"><Plus size={17} /> Create ticket</Link>}</Header>
    <section className="panel">{!review && <form className="ticket-filters" onSubmit={filter}>
      <label>Search<input name="q" placeholder="Search ticket descriptions" /></label>
      <Select label="Category" name="category" values={Object.keys(taxonomy.data || {})} />
      <Select label="Priority" name="priority" values={['P1', 'P2', 'P3', 'P4']} />
      <Select label="Status" name="status" values={['open', 'in_progress', 'awaiting_clarification', 'escalated', 'resolved']} />
      <button className="primary"><Search size={15} /> Search</button>
    </form>}
      <State remote={result}>{data => <>
        <TicketTable rows={data.items} review={review} />
        {(data.next_cursor || cursor) && <div className="pagination">
          {cursor && <button className="secondary" onClick={() => setCursor('')}>First page</button>}
          {data.next_cursor && <button className="secondary" onClick={() => setCursor(data.next_cursor)}>Next page <ArrowRight size={15} /></button>}
        </div>}
      </>}</State>
    </section></>
}

function NewTicket({ client, navigate }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const replay = useRef(null)
  async function submit(event) {
    event.preventDefault()
    const form = event.currentTarget
    const description = new FormData(form).get('description').trim()
    if (!description) {
      setError('Enter a description of the issue.')
      return
    }
    const body = { description }
    const snapshot = JSON.stringify(body)
    if (replay.current?.snapshot !== snapshot) replay.current = { snapshot, key: crypto.randomUUID() }
    setBusy(true); setError('')
    try {
      const ticket = await client('/tickets', { method: 'POST', key: replay.current.key, body })
      replay.current = null
      form.reset()
      navigate('/tickets/' + ticket.id, { startAnalysis: true })
    } catch (failure) { setError(friendlyError(failure, 'Unable to save the ticket. Please retry.')) } finally { setBusy(false) }
  }
  return <><Header title="Create Ticket" />
    <form className="panel ticket-form" onSubmit={submit}>
      <label>Problem description<textarea name="description" rows={5} maxLength={4000} required
        placeholder="What happened, who is affected, and how urgent is it?" /></label>
      {error && <p className="notice danger" role="alert">{error}</p>}
      <button className="primary" disabled={busy}><Sparkles size={16} />{busy ? 'Saving?' : 'Submit and analyze'}</button>
    </form></>
}

const REVIEW_REASONS = {
  provider_quota: 'AI service is temporarily unavailable.',
  classification_unavailable: 'AI classification is temporarily unavailable.',
  classification_uncertain: 'The AI was unsure about the classification.',
  conflicting_evidence: 'Historical cases point to different causes.',
  insufficient_historical_evidence: 'Historical cases do not sufficiently support a recommendation.',
  weak_historical_evidence: 'No strong historical match was found.',
  knowledge_base_incomplete: 'Historical evidence is temporarily unavailable.',
  knowledge_base_unavailable: 'Historical evidence is temporarily unavailable.',
  priority_provisional: 'The proposed priority needs confirmation.',
  missing_impact_or_urgency: 'The impact or urgency needs clarification.',
  unsafe_recommendation: 'An analyst needs to determine the next safe step.',
}
function reviewMessage(codes = []) {
  return codes.map(code => REVIEW_REASONS[code]).find(Boolean) || 'Analyst verification required.'
}

function Evidence({ evidence }) {
  const [expanded, setExpanded] = useState(null)
  if (!evidence.length) return <Empty>No similar historical tickets are available.</Empty>
  return <div className="table-scroll"><table className="ticket-table">
    <thead><tr><th>Historical ID</th><th>Issue</th><th>Category</th><th>Cosine similarity</th><th>Action</th></tr></thead>
    <tbody>{evidence.map(item => <React.Fragment key={item.historical_ticket_id}>
      <tr className={item.qualifies ? 'strong-match' : undefined}>
        <td data-label="Historical ID"><code>{item.historical_ticket_id}</code></td>
        <td data-label="Issue" className="issue-cell">{item.description || item.title}</td>
        <td data-label="Category">{display(item.category)}</td>
        <td data-label="Cosine similarity">{item.score.toFixed(4)} {item.qualifies && <Badge value="Strong match" color="good" />}</td>
        <td data-label="Action"><button className="secondary table-action" aria-expanded={expanded === item.historical_ticket_id}
          onClick={() => setExpanded(expanded === item.historical_ticket_id ? null : item.historical_ticket_id)}>
          {expanded === item.historical_ticket_id ? 'Hide Evidence' : 'View Evidence'}</button></td>
      </tr>
      {expanded === item.historical_ticket_id && <tr className="evidence-expanded"><td colSpan={5}>
        {item.root_cause && <p><strong>Root cause</strong><br />{item.root_cause}</p>}
        {!!item.resolution_steps?.length && <><strong>Historical resolution</strong>
          <ol>{item.resolution_steps.map((step, index) => <li key={index}>{step}</li>)}</ol></>}
        {item.excerpt && <blockquote>{item.excerpt}</blockquote>}
        {item.supporting_reason && <p>{item.supporting_reason}</p>}
        <Link className="quiet" to={'/knowledge/' + encodeURIComponent(item.historical_ticket_id)}
          state={{ backTo: location.pathname }}>Open historical record <ArrowRight size={15} /></Link>
      </td></tr>}
    </React.Fragment>)}</tbody></table></div>
}

function AnalysisPanel({ data, running }) {
  if (running || data?.state === 'running') return <div className="notice" role="status">
    <Sparkles size={17} /> Ticket saved. Analyzing the description and checking historical evidence?</div>
  if (!data) return <section className="panel"><h2>AI analysis</h2><p className="muted">Analysis is available after you run it.</p></section>
  const unavailable = data.state === 'failed' || data.reason_codes.includes('provider_quota')
  const evidenceUnavailable = !['ok', 'no_matches'].includes(data.retrieval_status)
  const classification = data.classification
  const source = data.source_type === 'historical_grounded' ? 'Historical Evidence-Based Recommendation'
    : data.source_type === 'tentative_ai' ? 'Tentative AI Recommendation'
      : unavailable ? 'AI Analysis Unavailable' : 'Evidence only'
  return <><section className="panel"><h2>AI Classification</h2>{classification ? <>
    <dl className="ticket-facts">{[
      ['Category', classification.category], ['Subcategory', classification.subcategory],
      ['Confidence', classification.confidence == null ? null : pct(classification.confidence)],
    ].filter(([, value]) => value != null).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      {data.effective_priority && <div><dt>{data.reason_codes.includes('priority_provisional') ? 'Provisional priority' : 'Priority'}</dt>
        <dd><Badge value={data.effective_priority} /></dd></div>}</dl>
    {!classification.category && <p className="muted">Classification unavailable.</p>}
    {classification.reason && <p className="muted">{classification.reason}</p>}
  </> : <p className="muted">Classification unavailable. An analyst can classify this ticket.</p>}</section>
    <section className="panel resolution-panel"><div className="panel-heading"><h2>Recommended Resolution</h2>
      <Badge value={source} color={data.source_type === 'historical_grounded' ? 'good' : data.source_type === 'tentative_ai' ? 'warn' : 'neutral'} /></div>
      {data.review_status === 'pending' && <p className="notice"><ShieldCheck size={17} /> Human Review Required</p>}
      {unavailable && <p className="muted">The AI service is temporarily unavailable. Your ticket has been saved.
        {data.review_status === 'pending' && ' It requires human review.'}</p>}
      {data.review_status === 'pending' && !unavailable && <p className="muted">{reviewMessage(data.reason_codes)}</p>}
      {data.recommendation?.paths?.map((path, index) => <div className="recommendation" key={index}>
        <h3>{path.title}</h3><ol className="resolution-steps">{path.steps.map((step, i) => <li key={i}>{step}</li>)}</ol>
        {path.prerequisites && <p><strong>Prerequisites</strong> {path.prerequisites}</p>}
        {path.risks && <p><strong>Risks</strong> {path.risks}</p>}
        {path.historical_ticket_id && <details><summary>Supporting evidence ? {path.historical_ticket_id}</summary>
          {path.excerpt && <blockquote>{path.excerpt}</blockquote>}{path.reason && <p>{path.reason}</p>}</details>}
      </div>)}
      {data.recommendation?.clarification?.map((message, index) => <p key={index}>{message}</p>)}
      {!data.recommendation && !unavailable && <p className="muted">There is no recommendation for this ticket yet.</p>}
    </section>
    <section className="panel"><h2>Similar Historical Tickets</h2>
      {evidenceUnavailable && !data.evidence.length ? <p className="muted">Historical evidence is temporarily unavailable.</p>
        : <Evidence evidence={data.evidence} />}</section>
  </>
}

function AnalystControls({ client, ticket, analysis, onSaved }) {
  const [action, setAction] = useState(null)
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [category, setCategory] = useState(ticket.category || '')
  const [handling, setHandling] = useState('')
  const dialog = useRef(null)
  const replay = useRef(null)
  const taxonomy = useRemote(() => action === 'classification' ? client('/taxonomy') : Promise.resolve(null), [client, action])
  const endpoint = '/tickets/' + ticket.id
  const completed = analysis?.state === 'completed'
  const pending = completed && analysis.review_status === 'pending'
  const canUseRecommendation = completed && analysis.review_status === 'reviewed' && Boolean(analysis.recommendation)

  function open(next) {
    setNotice('')
    setHandling('')
    setCategory(ticket.category || '')
    setAction(next)
    if (next === 'resolve') dialog.current.showModal()
  }

  async function submit(event) {
    event.preventDefault()
    const body = { ...Object.fromEntries([...new FormData(event.currentTarget)].filter(([, value]) => value)),
      expected_version: ticket.version }
    let route = '/feedback'
    let method = 'POST'
    if (action === 'resolve') {
      route = '/resolve'
      if (body.handling_method === 'ai_assisted') body.used_analysis_id = analysis.id
    } else if (action === 'escalate') {
      route = '/status'
      method = 'PATCH'
    } else if (action === 'status') {
      route = '/status'
      method = 'PATCH'
    } else if (completed) {
      body.analysis_id = analysis.id
      if (action === 'accept') {
        body.rating = 'useful'
        if (pending) body.review_outcome = 'reviewed'
      }
    }
    const signature = JSON.stringify([route, body])
    if (replay.current?.signature !== signature) replay.current = { signature, key: crypto.randomUUID() }
    setBusy(true)
    setNotice('')
    try {
      await client(endpoint + route, { method, body, key: replay.current.key })
      replay.current = null
      if (action === 'resolve') dialog.current.close()
      setAction(null)
      onSaved()
    } catch (failure) { setNotice(friendlyError(failure, 'Unable to save this action. Please retry.')) }
    finally { setBusy(false) }
  }
  const feedback = action === 'feedback'
  return <section className="panel"><h2>Analyst Actions</h2><div className="actions">
    <button className="secondary" disabled={!completed || !analysis.recommendation || busy} onClick={() => open('accept')}>Accept Recommendation</button>
    <button className="secondary" disabled={busy} onClick={() => open('classification')}>Edit Classification</button>
    <button className="secondary" disabled={busy} onClick={() => open('feedback')}>Provide Feedback</button>
    <button className="secondary" disabled={ticket.status === 'escalated' || busy} onClick={() => open('escalate')}>Escalate Ticket</button>
    <button className="primary" disabled={pending || busy} onClick={() => open('resolve')}>Confirm Resolution</button>
  </div>
    {pending && <p className="muted action-note">Record the review and its rationale before confirming resolution.</p>}
    {action !== 'resolve' && notice && <p className="notice danger" role="alert">{notice}</p>}
    {['accept', 'classification', 'feedback', 'escalate', 'status'].includes(action) &&
      <form className="action-form" key={action} onSubmit={submit}>
        {action === 'accept' && <><h3>Accept recommendation</h3>
          <p className="muted">This records your decision and leaves the ticket open.</p>
          <label>Acceptance rationale<textarea name="comment" rows={2} required={pending} maxLength={1000} /></label></>}
        {feedback && <><h3>Provide feedback</h3>
          {completed && <Select label="Rating" name="rating" values={['useful', 'incorrect', 'unresolved']} empty="Select rating" />}
          <label>Comment<textarea name="comment" rows={2} maxLength={1000} /></label>
          {pending && <label className="checkbox"><input type="checkbox" name="review_outcome" value="reviewed"
            onChange={event => { event.currentTarget.form.elements.comment.required = event.currentTarget.checked }} />
            Mark reviewed (include rationale)</label>}</>}
        {action === 'classification' && <><h3>Edit classification</h3><State remote={taxonomy}>{values => values && <>
          <Select label="Correct category" name="corrected_category" values={Object.keys(values)} value={category}
            onChange={event => setCategory(event.target.value)} empty="Keep current" />
          <Select label="Correct subcategory" name="corrected_subcategory" key={category} values={values[category] || []}
            empty="Keep current" defaultValue={category === ticket.category ? ticket.subcategory || '' : ''} />
          <div className="grid-two compact"><Select label="Correct impact" name="corrected_impact" values={levels} empty="Keep current" />
            <Select label="Correct urgency" name="corrected_urgency" values={levels} empty="Keep current" /></div>
        </>}</State></>}
        {action === 'escalate' && <><h3>Escalate ticket</h3><input type="hidden" name="status" value="escalated" />
          <label>Reason<textarea name="reason" rows={2} required maxLength={4000} /></label></>}
        {action === 'status' && <><h3>Update status</h3><Select label="New status" name="status" empty={null}
          values={['in_progress', 'awaiting_clarification', 'escalated'].filter(value => value !== ticket.status)} />
          <label>Reason<textarea name="reason" rows={2} required maxLength={4000} /></label></>}
        <div className="actions"><button className="primary" disabled={busy || (action === 'classification' && !taxonomy.data)}>
          {busy ? 'Saving?' : action === 'accept' ? 'Accept' : 'Save'}</button>
          <button className="secondary" type="button" disabled={busy} onClick={() => setAction(null)}>Cancel</button></div>
      </form>}
    <details className="additional-actions"><summary>Other status actions</summary>
      <button className="secondary" type="button" onClick={() => open('status')}>Update status</button></details>
    <dialog className="resolution-dialog" ref={dialog} aria-labelledby="confirm-title"
      onCancel={event => { if (busy) event.preventDefault() }} onClose={() => setAction(null)}>
      {action === 'resolve' && <form onSubmit={submit}>
        <h2 id="confirm-title">Confirm Resolution</h2>
        <label>What resolved the issue?<textarea name="resolution_summary" rows={3} required maxLength={4000} /></label>
        <details open><summary>Handling details</summary>
          <label>Handling method<select name="handling_method" required value={handling} onChange={event => setHandling(event.target.value)}>
            <option value="">Choose how the issue was resolved</option><option value="manual">Manual</option>
            {canUseRecommendation && <option value="ai_assisted">AI-assisted</option>}
          </select></label>
          <label>Controlled comparison group <span className="muted">Optional</span><input name="comparison_group_id" maxLength={120} /></label>
        </details>
        {notice && <p className="notice danger" role="alert">{notice}</p>}
        <div className="actions"><button className="primary" disabled={busy || !handling}>{busy ? 'Saving?' : 'Confirm'}</button>
          <button className="secondary" type="button" disabled={busy} onClick={() => dialog.current.close()}>Cancel</button></div>
      </form>}
    </dialog>
  </section>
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
      setError(friendlyError(failure, 'Analysis could not be started. Your ticket is saved. Please retry.'))
    } finally { setBusy(false) }
  }
  useEffect(() => {
    if (history.state?.startAnalysis) {
      history.replaceState({ ...history.state, startAnalysis: false }, '', location.href)
      analyze()
    }
  }, [id])
  useEffect(() => {
    if (!running && analysis.data?.state !== 'running') return
    const timer = setTimeout(() => { setRunning(false); analysis.refresh(); ticket.refresh() }, 2000)
    return () => clearTimeout(timer)
  }, [running, analysis.data])
  return <State remote={ticket} message="Unable to retrieve ticket information. Please retry.">{data => <>
    <Link className="quiet back" to={history.state?.fromReview ? '/review' : '/tickets'}>
      <ArrowLeft size={15} /> {history.state?.fromReview ? 'Human Review' : 'Tickets'}</Link>
    <Header title="Ticket Details">
      {data.status !== 'resolved' && <button disabled={busy || analysis.data?.state === 'running'} className="primary" onClick={analyze}>
        <Sparkles size={17} /> {busy ? 'Analyzing…' : analysis.data ? 'Run analysis again' : 'Run analysis'}</button>}</Header>
    {error && <div className="notice danger" role="alert">{error}</div>}
    <section className="panel"><div className="panel-heading"><h2>Ticket Overview</h2><Badge value={data.status} /></div>
      <div className="inline-meta"><code>{data.id}</code><span>Created {timestamp(data.created_at)}</span></div>
      <p className="preserve">{data.description}</p>
      {data.status === 'resolved' && <p className="notice"><CircleCheck size={17} />{data.resolution_summary} · {timestamp(data.resolved_at)}</p>}</section>
    <State remote={analysis}>{result => <AnalysisPanel data={result} running={busy} />}</State>
    {analyst && data.status !== 'resolved' && !analysis.loading && <AnalystControls key={data.version}
      client={client} ticket={data} analysis={analysis.data} onSaved={refresh} />}
    <details className="panel"><summary>Advanced Details</summary><dl className="ticket-facts">{[
        ['Application', data.application], ['Environment', data.environment],
        ['Assignment group', data.assignment_group], ['Current category', [data.category, data.subcategory].filter(Boolean).join(' / ')],
        ['Priority', data.priority], ['Impact', data.impact ?? analysis.data?.classification?.impact],
        ['Urgency', data.urgency ?? analysis.data?.classification?.urgency],
        ['Affected users', data.affected_users], ['Handling method', data.handling_method?.replaceAll('_', ' ')],
      ].filter(([, value]) => value != null && value !== '').map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      {data.diagnostic_logs && <details><summary>Submitted diagnostic notes</summary><pre>{data.diagnostic_logs}</pre></details>}
    </details>
  </>}</State>
}

function Historical({ client, id }) {
  const remote = useRemote(() => client('/historical-tickets/' + encodeURIComponent(id)), [client, id])
  return <State remote={remote}>{data => <><Link className="quiet back" to={history.state?.backTo || '/tickets'}><ArrowLeft size={15} /> Back to tickets</Link>
    <Header title={data.title} description={data.ticket_id}><Badge value={data.status} /></Header>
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

function SignIn({ onLogin }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      await onLogin({ email: fields.get('email'), password: fields.get('password') })
    } catch (failure) {
      setError(failure.status === 401 ? failure.message : friendlyError(failure, 'Unable to sign in. Please retry.'))
    } finally {
      setBusy(false)
    }
  }
  return <main><Header title="Sign in to AURA+" />
    <form className="panel action-form" onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="username" maxLength={254} required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" maxLength={200} required /></label>
      {error && <p className="notice danger" role="alert">{error}</p>}
      <button className="primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
    </form></main>
}

function App() {
  const [locationPath, setLocationPath] = useState(location.pathname)
  const [mobile, setMobile] = useState(false)
  const [token, setToken] = useState(() => sessionStorage.getItem('aura.session') || '')
  const signOut = React.useCallback(() => {
    sessionStorage.removeItem('aura.session')
    setToken('')
  }, [])
  const client = React.useCallback((path, options) => api(path, { ...options, token }).catch(error => {
    if (error.status === 401 && token && sessionStorage.getItem('aura.session') === token) signOut()
    throw error
  }), [token, signOut])
  const session = useRemote(() => client('/session'), [client])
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
  const user = session.data
  if (!user && session.error?.status === 401) return <SignIn onLogin={async body => {
    const response = await api('/auth/login', { method: 'POST', body })
    sessionStorage.setItem('aura.session', response.access_token)
    setToken(response.access_token)
  }} />
  if (!user) return <main><State remote={session}>{() => null}</State></main>
  const analyst = user?.role === 'analyst'
  const segments = locationPath.split('/').filter(Boolean)
  let page
  if (locationPath === '/') page = <Overview client={client} analyst={analyst} />
  else if (locationPath === '/tickets/new') page = <NewTicket client={client} navigate={navigate} />
  else if (locationPath === '/tickets') page = <Browse key="tickets" client={client} mode="tickets" />
  else if (segments[0] === 'tickets' && segments.length === 2) page = <TicketDetail key={segments[1]} client={client} id={segments[1]} analyst={analyst} />
  else if (analyst && locationPath === '/review') page = <Browse key="review" client={client} mode="review" />
  else if (analyst && segments[0] === 'knowledge' && segments.length === 2) page = <Historical key={segments[1]} client={client} id={decodeURIComponent(segments[1])} />
  else if (analyst && locationPath === '/analytics') page = <Analytics client={client} />
  else page = <Empty>This page is unavailable for your session.</Empty>
  return <div className="workspace"><aside className={mobile ? 'sidebar shown' : 'sidebar'}><Brand />
    <nav aria-label="Workspace">{NAV.filter(([, , , restricted]) => !restricted || analyst).map(([target, label, Icon]) => {
      const current = target === locationPath || (target === '/tickets' && segments[0] === 'tickets'
        && segments[1] !== 'new' && !history.state?.fromReview)
        || (target === '/review' && segments[0] === 'tickets' && Boolean(history.state?.fromReview))
      return <Link key={target} to={target} current={current} className={current ? 'nav-link selected' : 'nav-link'}>
        <Icon size={18} /> {label}</Link>
    })}</nav>
  </aside><div className="workspace-body"><div className="topbar"><button className="icon-button mobile-toggle" aria-label="Toggle navigation"
    aria-expanded={mobile} onClick={() => setMobile(!mobile)}>{mobile ? <X size={20} /> : <Menu size={20} />}</button>
    <span>AURA+ Service Desk</span>{token && <button className="secondary topbar-note" onClick={signOut}>Sign out</button>}</div>
    <main>{page}</main></div>
  </div>
}

createRoot(document.getElementById('root')).render(<App />)
