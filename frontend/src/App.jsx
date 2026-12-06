import React, { useEffect, useMemo, useState } from "react";
import { formatClock, formatEvent, showTargetAt, snapshotAt } from './replay.js';

const CASES = [
  ['A', 'Known positions', 'Known target and starts'],
  ['B', 'Target discovery', 'Unknown target, known starts'],
  ['C', 'Random deployment', 'Unknown target, random starts'],
  ['D', 'Byzantine baseline', 'Restricted malicious robot demo'],
  ['D2', 'Integrated Case D', 'Certified plans, quorum locks and faults'],
];
const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
const SPEEDS = [0.5, 1, 2, 4];

function Icon({ kind, size = 18 }) {
  const paths = {
    play: <path d="m8 5 11 7-11 7V5Z" />,
    pause: <><path d="M8 5v14" /><path d="M16 5v14" /></>,
    restart: <><path d="M3 12a9 9 0 1 0 3-6.7" /><path d="M3 3v6h6" /></>,
    step: <><path d="m5 5 10 7-10 7V5Z" /><path d="M19 5v14" /></>,
    chevron: <path d="m9 18 6-6-6-6" />,
    robot: <><rect x="5" y="7" width="14" height="13" rx="3" /><path d="M12 7V4M9 4h6M2 13h3M19 13h3" /><circle cx="9" cy="13" r="1" /><circle cx="15" cy="13" r="1" /></>,
    pulse: <><path d="M3 12h5l3-8 3 16 3-8h4" /></>,
    message: <path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8A8.5 8.5 0 0 1 12.5 20a8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7A8.4 8.4 0 0 1 4 11.5 8.5 8.5 0 0 1 12.5 3a8.5 8.5 0 0 1 8.5 8.5Z" />,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[kind]}</svg>;
}

function Stat({ label, value, helper }) {
  return <div className="stat"><span>{label}</span><strong>{value}</strong><small>{helper}</small></div>;
}

function Board({ result, current, reveal }) {
  const { rows, cols } = result.grid;
  const robotCells = new Map(current.robots.map(robot => [robot.position.join(','), robot]));
  const guardCells = new Set(result.surrounding_cells.map(position => position.join(',')));
  const cells = [];
  for (let row = 1; row <= rows; row++) {
    for (let col = 1; col <= cols; col++) {
      const key = `${row},${col}`;
      const robot = robotCells.get(key);
      const isTarget = result.target[0] === row && result.target[1] === col;
      const targetShown = isTarget && reveal;
      const guard = guardCells.has(key) && reveal;
      const classes = ['cell', guard ? 'guard' : '', targetShown ? 'target' : '', robot ? 'occupied' : ''].filter(Boolean).join(' ');
      cells.push(<div className={classes} key={key} role="gridcell" aria-label={`Row ${row}, column ${col}${robot ? `, ${robot.id}` : targetShown ? ', target' : ''}`}>
        {targetShown && <span className="target-mark">✕</span>}
        {robot && <span className={`robot-token ${robot.malicious ? 'bad' : ''}`} title={`${robot.id}${robot.malicious ? ' (malicious)' : ''}`}>{robot.id}</span>}
      </div>);
    }
  }
  return <div className="board-wrap"><div className="board" role="grid" aria-label="Robot grid" style={{ '--grid-cols': cols }}>{cells}</div></div>;
}

function App() {
  const [caseId, setCaseId] = useState('A');
  const [seed, setSeed] = useState(17);
  const [configurable, setConfigurable] = useState(false);
  const [population, setPopulation] = useState('4');
  const [configuration, setConfiguration] = useState('5,1');
  const [dimensions, setDimensions] = useState('7,7');
  const [fault, setFault] = useState('baseline');
  const [layout, setLayout] = useState('near');
  const [runId, setRunId] = useState(0);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [cursor, setCursor] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [messageFilter, setMessageFilter] = useState('ALL');

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    setResult(null);
    setCursor(0);
    setPlaying(false);
    const [robots, malicious] = configuration.split(',');
    const [rows, cols] = dimensions.split(',');
    const extra = caseId === 'D2' ? `&robots=${robots}&malicious=${malicious}&rows=${rows}&cols=${cols}&layout=${layout}&fault=${fault}` : (['A','B','C'].includes(caseId) && configurable ? `&configurable=true&robots=${population}&rows=${rows}&cols=${cols}` : '');
    fetch(`${API_URL}/api/simulations/${caseId}?seed=${seed}${extra}`, { signal: controller.signal })
      .then(async response => {
        if (!response.ok) throw new Error(`Backend returned HTTP ${response.status}`);
        return response.json();
      })
      .then(data => { if (!controller.signal.aborted) setResult(data); })
      .catch(err => { if (!controller.signal.aborted) setError(`${err.message}. Check that FastAPI is running at ${API_URL}.`); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [caseId, seed, runId, configuration, dimensions, fault, layout, configurable, population]);

  const max = result?.timeline?.length || 0;
  useEffect(() => {
    if (!playing || !result || cursor >= max) return undefined;
    const timeout = setTimeout(() => setCursor(previous => Math.min(previous + 1, max)), Math.max(20, 150 / speed));
    return () => clearTimeout(timeout);
  }, [playing, cursor, max, result, speed]);
  useEffect(() => { if (cursor >= max) setPlaying(false); }, [cursor, max]);

  const current = useMemo(() => snapshotAt(result, cursor), [result, cursor]);
  const reveal = showTargetAt(result, cursor);
  const currentMessages = current.messages;
  const messageTypes = useMemo(() => ['ALL', ...new Set((result?.timeline || []).filter(e => e.type === 'message').map(e => e.message_type))], [result]);
  const visibleMessages = currentMessages.filter(e => messageFilter === 'ALL' || e.message_type === messageFilter).slice(-45).reverse();
  const complete = result && cursor === max;
  const caseLabel = CASES.find(c => c[0] === caseId)?.[1];

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Icon kind="robot" size={23}/></div><div><strong>ROBOT ATTACK</strong><span>DISTRIBUTED SYSTEMS LAB</span></div></div>
      <div className="side-label">SIMULATION SCENARIOS</div>
      <nav aria-label="Simulation scenarios" className="case-nav">
        {CASES.map(([id, name, description]) => <button key={id} type="button" className={`case-option ${caseId === id ? 'selected' : ''}`} onClick={() => {setCaseId(id);setMessageFilter('ALL');}}>
          <span className="case-letter">{id}</span><span className="case-details"><b>{name}</b><small>{description}</small></span><Icon kind="chevron" size={15}/>
        </button>)}
      </nav>
      <div className="sidebar-bottom"><div className="system-dot"/><span>Simulation-driven playback</span><small>Robot decisions remain decentralized</small></div>
    </aside>

    <main className="main">
      <header className="topbar"><div className="crumb">PROJECT <span>/</span> CSCI 652 <span>/</span> SIMULATION</div><div className="top-right"><span className="top-indicator"/>PYTHON ENGINE <span className="top-divider">•</span> REACT DASHBOARD</div></header>
      <div className="content">
        <div className="page-heading"><div><div className="eyebrow">DISTRIBUTED COORDINATION SIMULATOR</div><h1>Robot Attack <span>Control Center</span></h1><p>Replay robot movements, communication and coordination decisions from the Python simulation.</p></div><div className="run-label">CASE {caseId} <span>{caseLabel}</span></div></div>
        <div className="toolbar">
          <div className="toolbar-meta"><span className="label-caps">SCENARIO</span><strong>{caseLabel}</strong></div>
          {(caseId === 'C' || caseId === 'D' || caseId === 'D2') && <label className="seed-group"><span className="label-caps">RANDOM SEED</span><input aria-label="Random seed" type="number" min="0" max="100000" value={seed} onChange={e => setSeed(Math.min(100000, Math.max(0, Number(e.target.value) || 0)))} /></label>}
          <button className="run-button" type="button" onClick={() => setRunId(n => n + 1)} disabled={loading}><Icon kind="restart" size={16}/> Run simulation</button>
        </div>
        {['A','B','C'].includes(caseId) && <div className="toolbar" style={{flexWrap:'wrap',gap:'12px'}}>
          <label className="seed-group"><span className="label-caps">MODE</span><select className="type-select" value={configurable?'configurable':'baseline'} onChange={e=>setConfigurable(e.target.value==='configurable')}><option value="baseline">Original baseline</option><option value="configurable">Configurable shared protocol</option></select></label>
          {configurable && <><label className="seed-group"><span className="label-caps">ROBOTS</span><select className="type-select" value={population} onChange={e=>setPopulation(e.target.value)}>{[4,5,6,7,8,9,10].map(n=><option key={n} value={n}>{n}</option>)}</select></label><label className="seed-group"><span className="label-caps">GRID</span><select className="type-select" value={dimensions} onChange={e=>setDimensions(e.target.value)}><option value="7,7">7 × 7</option><option value="9,9">9 × 9</option><option value="8,10">8 × 10</option><option value="11,7">11 × 7</option></select></label></>}
        </div>}
        {caseId === 'D2' && <div className="toolbar" style={{flexWrap:'wrap',gap:'12px'}}>
          <label className="seed-group"><span className="label-caps">ROBOTS / FAULT BOUND</span><select className="type-select" value={configuration} onChange={e=>setConfiguration(e.target.value)}><option value="5,1">5 / 1</option><option value="7,2">7 / 2</option><option value="10,3">10 / 3</option></select></label>
          <label className="seed-group"><span className="label-caps">GRID</span><select className="type-select" value={dimensions} onChange={e=>setDimensions(e.target.value)}><option value="7,7">7 × 7</option><option value="9,9">9 × 9</option><option value="8,10">8 × 10</option><option value="11,7">11 × 7</option></select></label>
          <label className="seed-group"><span className="label-caps">STARTS</span><select className="type-select" value={layout} onChange={e=>setLayout(e.target.value)}><option value="near">Favorable</option><option value="random">Random</option></select></label>
          <label className="seed-group"><span className="label-caps">FAULT</span><select className="type-select" value={fault} onChange={e=>setFault(e.target.value)}>{Object.entries({baseline:'False votes',silent:'Silent peers',duplicate:'Duplicate packets',delay:'Delayed packets',transient_loss:'First packet lost',within_budget_crash:'Crash within budget',crash:'Crash beyond budget',contention:'Stale request replay',loss:'Permanent grant loss',early:'Early intrusion',course:'Primary rotation + ACKs',course_loss:'Primary rotation + packet loss',course_restart:'Primary rotation + checkpoint restart'}).map(([v,t])=><option value={v} key={v}>{t}</option>)}</select></label>
        </div>}
        {loading && <div className="notice">Running the Python simulation and preparing its event trace…</div>}
        {error && <div className="notice error" role="alert">{error}</div>}
        {result && <>
          <div className="stats-grid">
            <Stat label="SIMULATION TIME" value={`${formatClock(current.time)} t`} helper="Replay event timestamp"/>
            <Stat label="COMPLETED MOVES" value={current.moves} helper={`${result.metrics?.moves ?? '—'} reported by simulation`}/>
            <Stat label="MESSAGES DELIVERED" value={currentMessages.length} helper="Observed message deliveries"/>
            <Stat label="RUN RESULT" value={complete ? result.status : 'REPLAYING'} helper={complete ? (result.success ? 'Demonstration complete' : 'Review run details') : `Event ${cursor} of ${max}`}/>
          </div>
          <div className="main-grid">
            <section className="panel board-panel"><div className="panel-heading"><div><div className="eyebrow">LIVE GRID</div><h2>Environment <span>{result.grid.rows} × {result.grid.cols}</span></h2></div><div className="legend"><span><i className="legend-bot"/> Robot</span><span><i className="legend-target"/> Target</span><span><i className="legend-guard"/> Guard cell</span></div></div>
              <Board result={result} current={current} reveal={reveal}/>
              <div className="board-footer"><span>{reveal ? 'Target location visible in replay' : 'Target hidden until a genuine discovery message is delivered'}</span><span>{current.robots.length} ROBOTS</span></div>
            </section>
            <section className="panel peers-panel"><div className="panel-heading"><div><div className="eyebrow">NETWORK NODES</div><h2>Robot Status</h2></div><span className="pill">{current.robots.length} connected</span></div>
              <div className="robot-list">{current.robots.map(robot => <div className="robot-row" key={robot.id}><span className={`robot-avatar ${robot.malicious ? 'bad' : ''}`}>{robot.id}</span><div className="robot-name"><strong>{robot.id} {robot.malicious && <em>MALICIOUS</em>}</strong><small>Position ({robot.position.join(', ')})</small></div><span className="robot-state">{complete ? (result.final_robots.find(r => r.id === robot.id)?.status || '—') : 'ACTIVE'}</span></div>)}</div>
              <div className="peer-note">Robot status labels are final-state values only at the end of replay; intermediate status transitions are not present in the event API.</div>
            </section>
          </div>
          <section className="panel playback-panel"><div className="panel-heading"><div><div className="eyebrow">TIMELINE CONTROLS</div><h2>Playback</h2></div><span className="timeline-index">EVENT {cursor.toLocaleString()} / {max.toLocaleString()}</span></div>
            <input className="timeline-slider" aria-label="Replay event" type="range" min="0" max={max} value={cursor} onChange={e => {setPlaying(false);setCursor(Number(e.target.value));}} />
            <div className="controls"><div className="control-buttons"><button type="button" className="icon-button" title="Restart replay" aria-label="Restart replay" onClick={() => {setCursor(0);setPlaying(false);}}><Icon kind="restart"/></button><button type="button" className="play-button" onClick={() => {if(cursor >= max)setCursor(0);setPlaying(!playing);}} aria-label={playing ? 'Pause playback' : 'Play playback'}><Icon kind={playing ? 'pause' : 'play'}/>{playing ? 'Pause' : 'Play'}</button><button type="button" className="icon-button" title="Next event" aria-label="Next event" onClick={() => {setPlaying(false);setCursor(n => Math.min(max,n+1));}}><Icon kind="step"/></button></div><div className="speed-controls"><span>PLAYBACK SPEED</span><select aria-label="Playback speed" value={speed} onChange={e => setSpeed(Number(e.target.value))}>{SPEEDS.map(s => <option value={s} key={s}>{s}×</option>)}</select></div></div>
          </section>
          <div className="bottom-grid">
            <section className="panel events-panel"><div className="panel-heading"><div><div className="eyebrow">COMMUNICATION</div><h2>Message Log</h2></div><select className="type-select" aria-label="Message type filter" value={messageFilter} onChange={e => setMessageFilter(e.target.value)}>{messageTypes.map(type => <option value={type} key={type}>{type === 'ALL' ? 'All message types' : type}</option>)}</select></div>
              <div className="event-list" aria-live="off">{visibleMessages.length ? visibleMessages.map(event => <div className="event-row" key={event.index}><span className="event-time">{formatClock(event.time)}</span><div><strong>{event.message_type}</strong><small>{event.sender} → {event.receiver}</small></div><span className="event-index">#{event.index}</span></div>) : <div className="empty-events">No messages delivered at this point in playback.</div>}</div>
            </section>
            <section className="panel summary-panel"><div className="panel-heading"><div><div className="eyebrow">EXPERIMENT DETAILS</div><h2>Run Summary</h2></div></div>
              <div className="summary-rows"><div><span>Case</span><strong>{result.case}</strong></div><div><span>Simulation status</span><strong>{result.status}</strong></div><div><span>Target surrounded</span><strong>{result.surrounded ? 'Yes' : 'No'}</strong></div><div><span>Events processed</span><strong>{result.events_processed?.toLocaleString()}</strong></div><div><span>Final movement count</span><strong>{result.metrics?.moves ?? result.metrics?.defender_moves ?? '—'}</strong></div><div><span>Reported message count</span><strong>{result.metrics?.messages ?? '—'}</strong></div></div>
              {result.case === 'D2' && <div className="summary-rows"><div><span>Certified plan</span><strong>{result.metrics.certified ? 'Yes' : 'No'}</strong></div><div><span>Quorum</span><strong>{result.metrics.quorum}</strong></div><div><span>Moves after commitment</span><strong>{result.metrics.post_commit_moves}</strong></div><div><span>Conflicting authorizations</span><strong>{result.metrics.authorization_conflicts}</strong></div><div><span>Physical denials</span><strong>{result.metrics.move_denials}</strong></div><div><span>Early intrusion observed</span><strong>{result.metrics.attacker_reached_neighbor ? 'Yes' : 'No'}</strong></div><div><span>Post-defense attempts blocked</span><strong>{result.metrics.post_defense_attempts_blocked}</strong></div></div>}
              <div className="summary-note">{result.note}</div>
              {result.events_truncated && <div className="notice error">The event trace was truncated; replay does not contain every processed event.</div>}
              {result.error && <div className="notice error">{result.error}</div>}
            </section>
          </div>
        </>}
        <footer className="footer">CSCI 652 • Robot Attack — Distributed Coordination Simulation <span>Playback uses recorded Python engine events, not centrally generated robot decisions.</span></footer>
      </div>
    </main>
  </div>;
}

export default App;
