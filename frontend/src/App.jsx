import { useCallback, useEffect, useMemo, useState } from 'react'
import { Activity, AlertTriangle, ArrowUpRight, Bell, Boxes, CalendarDays, ChevronDown, CircleHelp, Command, Gauge, LayoutDashboard, RefreshCw, Search, Settings2, ShieldCheck, Zap } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const money = n => new Intl.NumberFormat('en-US', { style:'currency', currency:'USD', maximumFractionDigits:0 }).format(n || 0)
const number = n => new Intl.NumberFormat('en-US').format(n || 0)
const dateLabel = x => new Date(`${x}T00:00:00`).toLocaleDateString('en-US', { month:'short', day:'numeric' })

function App() {
  const [filters, setFilters] = useState({ service:'all', start_date:'', end_date:'' })
  const [data, setData] = useState({ summary:null, services:[], trends:[], insights:[], health:null })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [lastUpdated, setLastUpdated] = useState(null)
  const query = useMemo(() => { const p = new URLSearchParams(); Object.entries(filters).forEach(([k,v]) => v && v !== 'all' && p.set(k,v)); return p.toString() }, [filters])

  const refresh = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const paths = ['/api/summary','/api/services','/api/trends','/api/insights','/api/health']
      const results = await Promise.all(paths.map(async p => { const res = await fetch(`${API}${p}${p.endsWith('health') ? '' : query ? `?${query}` : ''}`); if (!res.ok) { const body = await res.json().catch(() => ({})); throw new Error(body.detail || `Request failed (${res.status})`) } return res.json() }))
      setData({ summary:results[0], services:results[1].services, trends:results[2].trends, insights:results[3].insights, health:results[4] })
      setLastUpdated(new Date())
    } catch (e) { setError(e.message); setData(d => ({...d, health:null})) }
    finally { setLoading(false) }
  }, [query])
  useEffect(() => { refresh() }, [refresh])

  const s = data.summary
  const cards = [
    { label:'Total requests', value:number(s?.total_requests), icon:Activity, accent:'blue', detail:`${s?.records ?? 0} records in selection`, trend:'Observed total' },
    { label:'Total errors', value:number(s?.total_errors), icon:AlertTriangle, accent:'amber', detail:'Across selected services', trend:'Observed total' },
    { label:'Error rate', value:`${((s?.error_rate || 0)*100).toFixed(2)}%`, icon:ShieldCheck, accent:'green', detail:'Errors / total requests', trend:'Selected period' },
    { label:'Average p95 latency', value:s?.avg_p95_ms == null ? '—' : `${Math.round(s.avg_p95_ms)} ms`, icon:Gauge, accent:'violet', detail:`${s?.missing_latency_records || 0} missing samples`, trend:'Daily average' },
    { label:'Valid cost', value:money(s?.total_cost_usd), icon:Zap, accent:'cyan', detail:`${s?.valid_cost_records || 0} valid cost records`, trend:'USD' },
  ]
  const reset = () => setFilters({ service:'all', start_date:'', end_date:'' })

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Activity size={19}/></div><span>pulseboard</span></div>
      <div className="workspace"><div className="workspace-avatar">AC</div><div><strong>Acme Corporation</strong><small>Production workspace</small></div><ChevronDown size={15}/></div>
      <div className="nav-caption">WORKSPACE</div>
      <nav><a className="active"><LayoutDashboard size={17}/>Overview</a><a><Boxes size={17}/>Services<span className="nav-count">8</span></a><a><Activity size={17}/>Analytics</a><a><Bell size={17}/>Alerts<span className="alert-dot"/></a></nav>
      <div className="nav-caption tools-caption">MANAGE</div><nav><a><Settings2 size={17}/>Settings</a><a><CircleHelp size={17}/>Help center</a></nav>
      <div className="sidebar-bottom"><div className="plan-card"><div className="plan-icon"><Zap size={15}/></div><strong>Pulseboard Pro</strong><p>Unlock advanced insights and longer history.</p><button>Explore plans <ArrowUpRight size={13}/></button></div><div className="user-profile"><div className="user-avatar">PK</div><div><strong>Pawan Kumar</strong><small>Administrator</small></div><ChevronDown size={15}/></div></div>
    </aside>
    <main className="main-content">
      <header className="topbar"><div className="breadcrumbs"><span>Workspace</span><span className="crumb-sep">/</span><strong>Overview</strong></div><div className="top-actions"><button className="icon-button" aria-label="Search"><Search size={17}/></button><button className="icon-button notification" aria-label="Notifications"><Bell size={17}/><i/></button><div className="top-avatar">PK</div></div></header>
      <div className="page-wrap">
        <section className="page-heading"><div><div className="eyebrow"><span className="live-pulse"/>OPERATIONS CENTER</div><h1>Service overview</h1><p>Monitor performance, reliability, and spend across your services.</p></div><div className="heading-actions"><div className="updated">{lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}` : 'Waiting for data'}</div><button className="refresh-button" onClick={refresh} disabled={loading}><RefreshCw size={15} className={loading?'spin':''}/> Refresh</button></div></section>
        <section className="filter-bar"><div className="filter-label"><Settings2 size={16}/><span>Filters</span></div><label className="filter-control service-filter"><span>Service</span><select value={filters.service} onChange={e=>setFilters({...filters,service:e.target.value})}><option value="all">All services</option>{(data.health?.services || []).map(x=><option key={x}>{x}</option>)}</select><ChevronDown size={14}/></label><label className="filter-control"><CalendarDays size={15}/><span>From</span><input type="date" value={filters.start_date} onChange={e=>setFilters({...filters,start_date:e.target.value})}/></label><label className="filter-control"><CalendarDays size={15}/><span>To</span><input type="date" value={filters.end_date} onChange={e=>setFilters({...filters,end_date:e.target.value})}/></label><button className="reset-button" onClick={reset}>Reset</button><div className="filter-spacer"/><div className="connection"><span className={data.health?.status==='ok'?'connection-dot':'connection-dot off'}/>{data.health?.status==='ok'?'API connected':'API unavailable'}</div></section>
        {error && <div className="error-banner"><AlertTriangle size={17}/><div><strong>Could not load dashboard data</strong><span>{error}. Check that the API is running at {API}.</span></div><button onClick={refresh}>Retry</button></div>}
        <section className="kpi-grid">{cards.map(c=><article className="kpi-card" key={c.label}><div className="kpi-top"><span>{c.label}</span><div className={`kpi-icon ${c.accent}`}><c.icon size={17}/></div></div><div className="kpi-value">{loading&&!s?<span className="skeleton"/>:c.value}</div><div className="kpi-foot"><span>{c.detail}</span><span className="trend-tag">{c.trend}</span></div></article>)}</section>
        <section className="charts-grid"><article className="panel chart-panel"><div className="panel-heading"><div><div className="panel-title">Request volume</div><div className="panel-subtitle">Daily traffic across selected services</div></div><div className="legend"><i className="legend-blue"/>Requests <button aria-label="More request chart options"><ChevronDown size={14}/></button></div></div><div className="chart-area"><ResponsiveContainer width="100%" height="100%"><AreaChart data={data.trends} margin={{top:12,right:8,bottom:0,left:-14}}><defs><linearGradient id="requestsFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#3979f6" stopOpacity={.18}/><stop offset="100%" stopColor="#3979f6" stopOpacity={0}/></linearGradient></defs><CartesianGrid stroke="#edf0f5" vertical={false}/><XAxis dataKey="date" tickFormatter={dateLabel} tickLine={false} axisLine={false} tick={{fontSize:11,fill:'#929bad'}} minTickGap={28}/><YAxis tickFormatter={v=>`${(v/1000000).toFixed(1)}m`} tickLine={false} axisLine={false} tick={{fontSize:11,fill:'#929bad'}}/><Tooltip labelFormatter={dateLabel} formatter={v=>[number(v),'Requests']} contentStyle={{border:'1px solid #e9edf3',borderRadius:10,boxShadow:'0 8px 24px #17233b12'}}/><Area type="monotone" dataKey="requests" stroke="#3979f6" strokeWidth={2.4} fill="url(#requestsFill)" activeDot={{r:5,strokeWidth:2}}/></AreaChart></ResponsiveContainer>{!data.trends.length&&!loading&&<div className="chart-empty">No records for this filter</div>}</div></article>
          <article className="panel chart-panel"><div className="panel-heading"><div><div className="panel-title">Latency performance</div><div className="panel-subtitle">Average daily p95 response time</div></div><div className="legend"><i className="legend-purple"/>Avg. p95 <button aria-label="More latency chart options"><ChevronDown size={14}/></button></div></div><div className="chart-area"><ResponsiveContainer width="100%" height="100%"><LineChart data={data.trends} margin={{top:12,right:8,bottom:0,left:-14}}><CartesianGrid stroke="#edf0f5" vertical={false}/><XAxis dataKey="date" tickFormatter={dateLabel} tickLine={false} axisLine={false} tick={{fontSize:11,fill:'#929bad'}} minTickGap={28}/><YAxis tickFormatter={v=>`${v} ms`} tickLine={false} axisLine={false} tick={{fontSize:11,fill:'#929bad'}}/><Tooltip labelFormatter={dateLabel} formatter={v=>[v == null?'No sample':`${Math.round(v)} ms`,'Avg. p95']} contentStyle={{border:'1px solid #e9edf3',borderRadius:10,boxShadow:'0 8px 24px #17233b12'}}/><Line type="monotone" dataKey="avg_p95_ms" stroke="#8b6df6" strokeWidth={2.4} dot={false} activeDot={{r:5,strokeWidth:2}} connectNulls/></LineChart></ResponsiveContainer>{!data.trends.length&&!loading&&<div className="chart-empty">No records for this filter</div>}</div></article></section>
        <section className="lower-grid"><article className="panel table-panel"><div className="panel-heading table-heading"><div><div className="panel-title">Service health</div><div className="panel-subtitle">Performance by service · health uses error rate and p95 latency</div></div><button className="view-all" onClick={()=>document.getElementById('service-table')?.scrollIntoView({behavior:'smooth'})}>View details <ArrowUpRight size={14}/></button></div><div className="table-scroll"><table id="service-table"><thead><tr><th>SERVICE</th><th>REGION</th><th>REQUESTS</th><th>ERROR RATE</th><th>AVG P95</th><th>COST</th><th>STATUS</th></tr></thead><tbody>{data.services.map(row=><tr key={row.service}><td><span className="service-symbol">{row.service.slice(0,1).toUpperCase()}</span><strong>{row.service}</strong></td><td><span className="region">{row.region}</span></td><td>{number(row.total_requests)}</td><td><span className={row.error_rate>=.02?'bad-rate':row.error_rate>=.01?'warn-rate':''}>{(row.error_rate*100).toFixed(2)}%</span></td><td>{row.avg_p95_ms==null?'—':`${Math.round(row.avg_p95_ms)} ms`}</td><td>{money(row.total_cost_usd)}</td><td><span className={`status ${row.health}`}><i/>{row.health}</span></td></tr>)}</tbody></table>{!data.services.length&&!loading&&<div className="table-empty">No services match these filters.</div>}</div><div className="table-footer"><span>Showing <strong>{data.services.length}</strong> services</span><span className="health-legend"><i className="healthy-dot"/>Healthy <i className="watch-dot"/>Watch <i className="critical-dot"/>Critical</span></div></article>
          <article className="panel insights-panel"><div className="panel-heading"><div><div className="panel-title"><span className="insight-spark"><Zap size={15}/></span>Operational insights</div><div className="panel-subtitle">Signals from your selected data</div></div><span className="insight-count">{data.insights.length} signals</span></div><div className="insights-list">{data.insights.slice(0,5).map((item,i)=><div className="insight-item" key={`${item.kind}-${i}`}><div className={`insight-icon ${item.severity}`}><i/></div><div><strong>{item.title}</strong><p>{item.description}</p></div></div>)}{!data.insights.length&&!loading&&<div className="insight-empty">No notable signals in this selection.</div>}</div><div className="threshold-note"><CircleHelp size={14}/> Watch at 1% errors / 500 ms · Critical at 2% / 1,000 ms</div></article></section>
        <footer className="page-footer"><span><Command size={13}/> Pulseboard Operations</span><span>Data window {data.health?.date_range?.start || '—'} – {data.health?.date_range?.end || '—'} <b>·</b> refresh to sync</span></footer>
      </div>
    </main>
  </div>
}

export default App
