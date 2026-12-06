import React, { useEffect, useMemo, useRef, useState } from "react";
import { formatClock, formatEvent, showTargetAt, snapshotAt, cursorAtTime } from './replay.js';

const CASES = [
  ['A', 'Known positions', 'Known target and starts'],
  ['B', 'Target discovery', 'Unknown target, known starts'],
  ['C', 'Random deployment', 'Unknown target, random starts'],
  ['D', 'Byzantine baseline', 'Restricted malicious robot demo'],
  ['D2', 'Integrated Case D', 'Certified plans, quorum locks and faults'],
];
const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
const SPEEDS = [0.5, 1, 2, 4, 8, 16];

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

const FAULTS = {mobile:'Mobile attackers · within fault bound',mobile_over_budget:'Mobile attackers · beyond fault bound',baseline:'False votes',silent:'Silent peers',duplicate:'Duplicate packets',delay:'Delayed packets',transient_loss:'First packet lost',within_budget_crash:'Crash within budget',crash:'Crash beyond budget',contention:'Stale request replay',loss:'Permanent grant loss',early:'Early intrusion',course:'Primary rotation + ACKs',course_loss:'Primary rotation + packet loss',course_restart:'Primary rotation + checkpoint restart'};

// Fixed, reproducible demonstration inputs, not predetermined outcomes.
const OUTCOME_DEMOS = [
  {title:'Defense success',description:'Four benign guards; no malicious intrusion.',robots:5,malicious:1,fault:'mobile',starts:[[3,4],[4,6],[6,4],[4,2],[7,7]]},
  {title:'Partial compromise',description:'One malicious guard; the other three cells can still be filled by benign robots.',robots:5,malicious:1,fault:'mobile',starts:[[1,1],[1,7],[7,1],[7,7],[3,3]]},
  {title:'Two-cell compromise',description:'Two benign and two malicious guards; 16 robots, five malicious, within the protocol fault bound.',robots:16,malicious:5,fault:'mobile',starts:[[4,2],[4,6],[6,4],[3,4],[7,1],[1,6],[2,6],[1,1],[7,2],[3,1],[7,3],[3,3],[2,7],[2,3],[6,6],[2,2]]},
  {title:'Three-cell compromise',description:'One benign and three malicious guards; adverse experiment beyond the fault bound.',robots:9,malicious:5,fault:'mobile_over_budget',starts:[[4,2],[4,6],[6,4],[3,4],[3,3],[7,1],[1,6],[2,6],[1,1]]},
  {title:'Full takeover',description:'Five attackers, outside the Byzantine fault bound. Four can capture the perimeter.',robots:9,malicious:5,fault:'mobile_over_budget',starts:[[1,1],[1,7],[7,1],[7,7],[2,4],[4,6],[6,4],[4,2],[7,5]]},
];
function PresentationDemos({onRun,loading}) {
  return <section className="panel custom-panel"><div className="panel-heading"><div><div className="eyebrow">PRESENTATION · CASE D</div><h2>Possible final outcomes</h2></div><span className="pill">Actual simulation</span></div><div className="outcome-demos">{OUTCOME_DEMOS.map((demo,i)=><article className="outcome-card" key={demo.title}><div className="eyebrow">DEMO {i+1}</div><h3>{demo.title}</h3><p>{demo.description}</p><div className="outcome-population"><span>{demo.robots-demo.malicious} benign</span><span>{demo.malicious} malicious</span></div><button className="run-button" type="button" disabled={loading} onClick={()=>onRun({case:'D2',rows:7,cols:7,robots:demo.robots,malicious:demo.malicious,target:[4,4],starts:demo.starts,seed:17,fault:demo.fault})}><Icon kind="play" size={16}/> Run demo</button></article>)}</div><p className="outcome-caption">Each button runs the Python simulation with a fixed seed and layout. The recorded result is calculated by the engine, not scripted by the UI.</p></section>;
}

// The icons are spectator annotations only. All positions still come from the engine.
function Ghost({ id, malicious = false, crash = false }) {
  return <span className={`arcade-ghost ${malicious ? 'malicious' : ''} ${crash ? 'crash-designation' : ''}`} title={`${id}${malicious ? ' — malicious' : crash ? ' — scheduled crash' : ''}`}>
    <svg viewBox="0 0 36 36" aria-hidden="true"><path className="ghost-body" d="M4 31V17a14 14 0 0 1 28 0v14l-7-5-7 5-7-5z"/><ellipse cx="13" cy="16" rx="4" ry="5" fill="white"/><ellipse cx="24" cy="16" rx="4" ry="5" fill="white"/><circle cx="14" cy="17" r="2" fill="#111a38"/><circle cx="25" cy="17" r="2" fill="#111a38"/></svg>
    <b>{id}</b>{malicious && <span className="threat-mark" aria-label="Malicious">!</span>}{crash && <span className="threat-mark" aria-label="Scheduled crash">×</span>}
  </span>;
}
function TargetToken() { return <span className="arcade-target" title="Static target" aria-label="Static target"><svg viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="15" fill="#ffdb55"/><circle cx="18" cy="18" r="10" fill="none" stroke="#9b5b0e" strokeWidth="2"/><path d="M18 9v18M9 18h18" stroke="#9b5b0e" strokeWidth="2"/></svg><b>T</b></span>; }

function CustomEditor({ caseId, seed, onRun, loading, hidden }) {
  const isD = caseId === 'D' || caseId === 'D2';
  const [rows,setRows] = useState(7), [cols,setCols] = useState(7);
  const [count,setCount] = useState(isD?5:4), [faultCount,setFaultCount] = useState(1);
  const [fault,setFault] = useState(isD?'mobile':'baseline');
  const [target,setTarget] = useState([4,4]);
  const [starts,setStarts] = useState(isD?[[3,4],[4,6],[6,4],[4,2],[3,3]]:[[1,1],[1,7],[7,1],[7,7]]);
  const [slot,setSlot] = useState('target');
  const [randomStarts,setRandomStarts] = useState(false);
  const [editError,setEditError] = useState('');
  const k = count, f = isD ? faultCount : 0;
  const maxRobots = isD ? 16 : 10;
  const overBudget = fault==='mobile_over_budget';
  const same = (a,b) => a && b && a[0]===b[0] && a[1]===b[1];
  const inside = p => p && p[0]>=1 && p[0]<=rows && p[1]>=1 && p[1]<=cols;
  const guards = inside(target) ? Number(target[0]>1)+Number(target[0]<rows)+Number(target[1]>1)+Number(target[1]<cols) : 0;
  const validStarts = Array.from({length:k},(_,i)=>inside(starts[i])&&!same(starts[i],target)?starts[i]:null);
  const crashIndex = isD && fault==='within_budget_crash' ? k-f : -1;
  const isMalicious = i => isD && i >= k-f && i!==crashIndex;
  const issue = !inside(target) ? 'Place a target inside the grid.' : isD && (guards!==4 || k-f<4 || (overBudget ? f<4||f>5||k>=3*f+1 : f>5||k<3*f+1)) ? (overBudget?'Adverse demo: 4–5 attackers, four or more defenders, k < 3f+1, interior target.':'Case D needs an interior target, k ≥ 3f+1, and at least four benign robots.') : !isD && k<guards ? 'Not enough robots to cover the target neighbors.' : !randomStarts && (validStarts.some(p=>!p) || new Set(validStarts.map(p=>p?.join(','))).size!==k) ? 'Place every robot in a distinct free cell.' : '';
  const choose = (r,c) => {
    const p=[r,c]; setEditError('');
    if(slot==='target') {
      if(isD && (r===1||r===rows||c===1||c===cols)){setEditError('Case D target must be interior.');return;}
      if(!randomStarts && validStarts.some(v=>same(v,p))){setEditError('Move the robot before placing the target.');return;}
      setTarget(p);return;
    }
    if(randomStarts)return;
    const i=Number(slot);
    if(same(target,p)||validStarts.some((v,j)=>i!==j&&same(v,p))){setEditError('This cell is already occupied.');return;}
    setStarts(old=>Array.from({length:k},(_,j)=>j===i?p:old[j]||null));
    setSlot(i+1<k?String(i+1):'target');
  };
  const randomize = () => {
    if(!inside(target))return;
    const cells=[];for(let r=1;r<=rows;r++)for(let c=1;c<=cols;c++)if(!same([r,c],target))cells.push([r,c]);
    // Explicit sampled positions are sent to the backend, preserving reproducibility.
    for(let i=cells.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[cells[i],cells[j]]=[cells[j],cells[i]];}
    setStarts(cells.slice(0,k));setRandomStarts(false);setEditError('');
  };
  const numeric = (value,set,min,max) => {const n=Number(value);if(Number.isFinite(n))set(Math.max(min,Math.min(max,Math.trunc(n))));setEditError('');};
  const resize = (value,set,min,max) => {numeric(value,set,min,max);setSlot('target');};
  return <section className="panel custom-panel" hidden={hidden} style={hidden?{display:"none"}:undefined}><div className="panel-heading"><div><div className="eyebrow">LEVEL EDITOR · CASE {isD?'D':caseId}</div><h2>Build your own arena</h2></div><span className="pill">1-based coordinates</span></div>
    <div className="custom-fields">
      <label className="seed-group"><span className="label-caps">ROWS (5–15)</span><input aria-label="Grid rows" type="number" min="5" max="15" value={rows} onChange={e=>resize(e.target.value,setRows,5,15)}/></label>
      <label className="seed-group"><span className="label-caps">COLUMNS (5–15)</span><input aria-label="Grid columns" type="number" min="5" max="15" value={cols} onChange={e=>resize(e.target.value,setCols,5,15)}/></label>
      <label className="seed-group"><span className="label-caps">ROBOTS (1–{maxRobots})</span><input aria-label="Robot count" type="number" min="1" max={maxRobots} value={k} onChange={e=>resize(e.target.value,setCount,1,maxRobots)}/></label>
      {isD && <><label className="seed-group"><span className="label-caps">{overBudget?"ACTUAL ATTACKERS":"FAULT BOUND"}</span><input aria-label="Malicious robot count" type="number" min={overBudget?4:1} max={5} value={f} onChange={e=>{const n=Math.max(overBudget?4:1,Math.min(5,Math.trunc(Number(e.target.value)||1)));setFaultCount(n);if(!overBudget)setCount(old=>Math.max(old,3*n+1,n+4));else setCount(old=>Math.max(n+4,Math.min(old,3*n)));setSlot('target');setEditError('');}}/></label><label className="seed-group"><span className="label-caps">FAULT</span><select className="type-select" value={fault} onChange={e=>{const next=e.target.value;setFault(next);if(next==='mobile_over_budget'){setCount(8);setFaultCount(4);}else if(overBudget){setCount(5);setFaultCount(1);}setSlot('target');}}>{Object.entries(FAULTS).map(([v,t])=><option value={v} key={v}>{t}</option>)}</select></label></>}
      <label className="seed-group"><span className="label-caps">START POSITIONS</span><select className="type-select" value={randomStarts?'random':'manual'} onChange={e=>{setRandomStarts(e.target.value==='random');setSlot('target');setEditError('');}}><option value="manual">Place manually</option><option value="random">Runner defaults (seeded in C/D)</option></select></label>
    </div>
    <div className="editor-layout"><div className="editor-board"><div className="board arcade-board" role="group" aria-label="Editable grid" style={{'--grid-cols':cols,aspectRatio:`${cols}/${rows}`}}>{Array.from({length:rows*cols},(_,i)=>{const r=Math.floor(i/cols)+1,c=i%cols+1,p=[r,c],index=randomStarts?-1:validStarts.findIndex(v=>same(v,p)),isTarget=same(target,p);return <button type="button" key={i} className={`cell ${isTarget?'target':''}`} aria-label={`Row ${r}, column ${c}${isTarget?', target':index>=0?`, R${index+1}${isMalicious(index)?', malicious':''}`:''}`} onClick={()=>choose(r,c)}>{isTarget?<TargetToken/>:index>=0?<Ghost id={`R${index+1}`} malicious={isMalicious(index)} crash={index===crashIndex}/>:<span className="arcade-dot"/>}</button>;})}</div></div>
      <div className="editor-tools"><h3>Place on the grid</h3><p>Select a token, then click its cell. Robot identities are assigned by the existing runner.</p><label className="seed-group"><span className="label-caps">SELECT TOKEN</span><select className="type-select" value={slot} onChange={e=>setSlot(e.target.value)}><option value="target">Target</option>{!randomStarts && Array.from({length:k},(_,i)=><option value={i} key={i}>R{i+1}{isMalicious(i)?' — malicious':i===crashIndex?' — scheduled crash':' — benign'}</option>)}</select></label>
      {isD && overBudget && <p className="notice error">Negative experiment: actual attackers exceed the configured protocol bound. No Byzantine guarantee is claimed.</p>}
      <div className="editor-coordinate">Target: {inside(target)?`(${target.join(', ')})`:'not placed'}</div>
      <button type="button" className="editor-button" onClick={randomize}>Randomize positions now</button><button type="button" className="editor-button" onClick={()=>{setStarts([]);setRandomStarts(false);setSlot('0');setEditError('');}}>Clear robot positions</button>
      <p>{randomStarts?'The runner will generate the starting layout.':`${validStarts.filter(Boolean).length}/${k} robots placed.`} {isD?'Custom D uses the integrated runner. Red ! marks a Byzantine robot. A crash may replace one Byzantine identity in the within-budget fault.':''}</p>
      <p>Editor information is visible only to the human operator. Cases B–D still discover the target locally; C/D do not receive other initial positions.</p>
      {(editError||issue)&&<div className="notice error" role="alert">{editError||issue}</div>}
      <button type="button" className="run-button" disabled={loading||!!issue} onClick={()=>{setEditError('');onRun({case:isD?'D2':caseId,rows,cols,robots:k,malicious:f,target,starts:randomStarts?null:validStarts,seed,fault:isD?fault:'baseline'});}}>Run custom simulation</button></div></div>
    </section>;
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
        {targetShown && <TargetToken/>}
        {robot && <Ghost id={robot.id} malicious={robot.malicious}/>}
        {!robot && !targetShown && <span className="arcade-dot"/>}
      </div>);
    }
  }
  return <div className="board-wrap"><div className="board arcade-board" role="grid" aria-label="Robot grid" style={{ '--grid-cols': cols, aspectRatio: `${cols}/${rows}` }}>{cells}</div></div>;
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
  const [custom, setCustom] = useState(false);
  const [presentation, setPresentation] = useState(false);
  const [customRequest, setCustomRequest] = useState(null);
  const [spectator, setSpectator] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [cursor, setCursor] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(4);
  const playbackTime = useRef(0);
  const [messageFilter, setMessageFilter] = useState('ALL');
  // Draft edits do not rerun a submitted custom configuration.
  const presetKey = custom ? null : [caseId, seed, configuration, dimensions, fault, layout, configurable, population].join('|');

  useEffect(() => {
    if (custom && !customRequest) {setResult(null);setLoading(false);setError('');setPlaying(false);return;}
    const controller = new AbortController();
    setLoading(true);
    setError('');
    setResult(null);
    setCursor(0);
    setPlaying(false);
    const [robots, malicious] = configuration.split(',');
    const [rows, cols] = dimensions.split(',');
    const extra = caseId === 'D2' ? `&robots=${robots}&malicious=${malicious}&rows=${rows}&cols=${cols}&layout=${layout}&fault=${fault}` : (['A','B','C'].includes(caseId) && configurable ? `&configurable=true&robots=${population}&rows=${rows}&cols=${cols}` : '');
    const url = custom ? `${API_URL}/api/simulations/custom` : `${API_URL}/api/simulations/${caseId}?seed=${seed}${extra}`;
    const options = custom ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(customRequest),signal:controller.signal} : {signal:controller.signal};
    fetch(url, options)
      .then(async response => {
        if (!response.ok) {const body=await response.json().catch(()=>({}));throw new Error(typeof body.detail==='string'?body.detail:`Backend returned HTTP ${response.status}`);}
        return response.json();
      })
      .then(data => { if (!controller.signal.aborted) {setResult(data);playbackTime.current=0;if(custom)setPlaying(true);} })
      .catch(err => { if (!controller.signal.aborted) setError(err.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [presetKey, runId, custom, customRequest]);

  const max = result?.timeline?.length || 0;
  useEffect(() => {
    if (!playing || !result) return undefined;
    const events = result.timeline;
    const timer = setInterval(() => {
      playbackTime.current += 0.05 * speed;
      setCursor(previous => Math.max(previous, cursorAtTime(events, playbackTime.current)));
    }, 50);
    return () => clearInterval(timer);
  }, [playing, result, speed]);
  useEffect(() => { if (cursor >= max) setPlaying(false); }, [cursor, max]);

  const current = useMemo(() => snapshotAt(result, cursor), [result, cursor]);
  const reveal = spectator || showTargetAt(result, cursor);
  const currentMessages = current.messages;
  const messageTypes = useMemo(() => ['ALL', ...new Set((result?.timeline || []).filter(e => e.type === 'message').map(e => e.message_type))], [result]);
  const visibleMessages = currentMessages.filter(e => messageFilter === 'ALL' || e.message_type === messageFilter).slice(-45).reverse();
  const complete = result && cursor === max;
  const mobileRun = result?.metrics?.attacker_moves !== undefined;
  const replayGuardKeys = new Set((result?.surrounding_cells || []).map(p=>p.join(',')));
  const replayGuards = current.robots.filter(r=>replayGuardKeys.has(r.position.join(',')));
  const replayMaliciousGuards = replayGuards.filter(r=>r.malicious).length;
  // Derive the spectator breach marker from recorded positions/events, including
  // initial intrusion and manual stepping through equal-time events.
  const breachIndex = useMemo(() => {
    if (!mobileRun) return null;
    const guards = new Set(result.surrounding_cells.map(p=>p.join(',')));
    const bad = new Set(result.initial_robots.filter(r=>r.malicious).map(r=>r.id));
    if (result.initial_robots.some(r=>bad.has(r.id)&&guards.has(r.position.join(',')))) return 0;
    const event = result.timeline.find(e=>e.type==='move_completed'&&bad.has(e.robot_id)&&guards.has(e.to.join(',')));
    return event?.index ?? null;
  }, [result, mobileRun]);
  const breachSoFar = breachIndex !== null && cursor >= breachIndex;
  const caseLabel = CASES.find(c => c[0] === caseId)?.[1];

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Icon kind="robot" size={23}/></div><div><strong>ROBOT ATTACK</strong><span>DISTRIBUTED SYSTEMS LAB</span></div></div>
      <div className="side-label">SIMULATION SCENARIOS</div>
      <nav aria-label="Simulation scenarios" className="case-nav">
        {CASES.map(([id, name, description]) => <button key={id} type="button" className={`case-option ${caseId === id && !presentation ? 'selected' : ''}`} onClick={() => {if(id!==caseId || presentation){setCaseId(id);setCustomRequest(null);setMessageFilter('ALL');if(presentation){setPresentation(false);setCustom(false);}}}}>
          <span className="case-letter">{id}</span><span className="case-details"><b>{name}</b><small>{description}</small></span><Icon kind="chevron" size={15}/>
        </button>)}
      </nav>
      <div className="side-label">PRESENTATION</div>
      <button type="button" className={`case-option ${presentation?'selected':''}`} onClick={()=>{setCaseId('D2');setCustom(true);setPresentation(true);setCustomRequest(null);setPlaying(false);setMessageFilter('ALL');}}><span className="case-letter"><Icon kind="play"/></span><span className="case-details"><b>Possible final outcomes</b><small>One-click Case D demos</small></span><Icon kind="chevron" size={15}/></button>
      <div className="sidebar-bottom"><div className="system-dot"/><span>Simulation-driven playback</span><small>Robot decisions remain decentralized</small></div>
    </aside>

    <main className="main">
      <header className="topbar"><div className="crumb">PROJECT <span>/</span> CSCI 652 <span>/</span> SIMULATION</div><div className="top-right"><span className="top-indicator"/>PYTHON ENGINE <span className="top-divider">•</span> REACT DASHBOARD</div></header>
      <div className="content">
        <div className="page-heading"><div><div className="eyebrow">DISTRIBUTED COORDINATION SIMULATOR</div><h1>Robot Attack <span>Control Center</span></h1><p>Replay robot movements, communication and coordination decisions from the Python simulation.</p></div><div className="run-label">CASE {custom && caseId==='D2'?'D':caseId} <span>{presentation?'Presentation demos':custom?'Custom arena':caseLabel}</span></div></div>
        <div className="toolbar">
          <div className="toolbar-meta"><span className="label-caps">SCENARIO</span><strong>{caseLabel}</strong></div>
          {!presentation && (custom || caseId === 'C' || caseId === 'D' || caseId === 'D2') && <label className="seed-group"><span className="label-caps">RANDOM SEED</span><input aria-label="Random seed" type="number" min="0" max="100000" value={seed} onChange={e => setSeed(Math.min(100000, Math.max(0, Math.trunc(Number(e.target.value) || 0))))} /></label>}
          <label className="seed-group"><span className="label-caps">SETUP</span><select className="type-select" value={presentation?'presentation':custom?'custom':'preset'} onChange={e=>{const next=e.target.value;setCustom(next!=='preset');setPresentation(next==='presentation');if(next==='presentation')setCaseId('D2');setCustomRequest(null);}}><option value="preset">Preset simulation</option><option value="custom">Custom arena</option><option value="presentation">Presentation demos</option></select></label>
          {!custom && <button className="run-button" type="button" onClick={() => setRunId(n => n + 1)} disabled={loading}><Icon kind="restart" size={16}/> Run simulation</button>}
        </div>
        {custom && !presentation && <CustomEditor key={caseId} caseId={caseId} seed={seed} loading={loading} onRun={setCustomRequest} hidden={!!customRequest}/>}
        {presentation && !customRequest && <PresentationDemos onRun={request=>{setSpectator(true);setCustomRequest(request);}} loading={loading}/>}
        {custom && customRequest && <div className="toolbar"><button type="button" className="editor-button" onClick={()=>{setPlaying(false);setCustomRequest(null);}}>{presentation?'← Choose another demo':'← Edit arena'}</button><button type="button" className="run-button" disabled={loading} onClick={()=>setRunId(n=>n+1)}>Run again</button></div>}
        {!custom && ['A','B','C'].includes(caseId) && <div className="toolbar" style={{flexWrap:'wrap',gap:'12px'}}>
          <label className="seed-group"><span className="label-caps">MODE</span><select className="type-select" value={configurable?'configurable':'baseline'} onChange={e=>setConfigurable(e.target.value==='configurable')}><option value="baseline">Original baseline</option><option value="configurable">Configurable shared protocol</option></select></label>
          {configurable && <><label className="seed-group"><span className="label-caps">ROBOTS</span><select className="type-select" value={population} onChange={e=>setPopulation(e.target.value)}>{[4,5,6,7,8,9,10].map(n=><option key={n} value={n}>{n}</option>)}</select></label><label className="seed-group"><span className="label-caps">GRID</span><select className="type-select" value={dimensions} onChange={e=>setDimensions(e.target.value)}><option value="7,7">7 × 7</option><option value="9,9">9 × 9</option><option value="8,10">8 × 10</option><option value="11,7">11 × 7</option></select></label></>}
        </div>}
        {!custom && caseId === 'D2' && <div className="toolbar" style={{flexWrap:'wrap',gap:'12px'}}>
          <label className="seed-group"><span className="label-caps">ROBOTS / FAULT BOUND</span><select className="type-select" value={configuration} onChange={e=>setConfiguration(e.target.value)}><option value="5,1">5 / 1</option><option value="7,2">7 / 2</option><option value="10,3">10 / 3</option><option value="13,4">13 / 4</option><option value="16,5">16 / 5</option></select></label>
          <label className="seed-group"><span className="label-caps">GRID</span><select className="type-select" value={dimensions} onChange={e=>setDimensions(e.target.value)}><option value="7,7">7 × 7</option><option value="9,9">9 × 9</option><option value="8,10">8 × 10</option><option value="11,7">11 × 7</option></select></label>
          <label className="seed-group"><span className="label-caps">STARTS</span><select className="type-select" value={layout} onChange={e=>setLayout(e.target.value)}><option value="near">Favorable</option><option value="random">Random</option></select></label>
          <label className="seed-group"><span className="label-caps">FAULT</span><select className="type-select" value={fault} onChange={e=>setFault(e.target.value)}>{Object.entries(FAULTS).filter(([v])=>v!=='mobile_over_budget').map(([v,t])=><option value={v} key={v}>{t}</option>)}</select></label>
        </div>}
        {loading && <div className="notice">Running the Python simulation and preparing its event trace…</div>}
        {error && <div className="notice error" role="alert">{error}</div>}
        {result && (!custom || customRequest) && <>
          <div className="stats-grid">
            <Stat label="SIMULATION TIME" value={`${formatClock(current.time)} t`} helper="Replay event timestamp"/>
            <Stat label="COMPLETED MOVES" value={current.moves} helper={complete ? `${result.metrics?.attacker_moves!==undefined ? (result.metrics.moves+result.metrics.attacker_moves) : (result.metrics?.moves ?? '—')} reported by simulation` : 'Recorded completed moves'}/>
            <Stat label="MESSAGES DELIVERED" value={currentMessages.length} helper="Observed message deliveries"/>
            <Stat label="RUN RESULT" value={complete ? result.status : 'REPLAYING'} helper={complete ? (result.success ? 'Demonstration complete' : 'Review run details') : `Recorded event ${cursor} of ${max}`} />
          </div>
          <div className="main-grid">
            <section className="panel board-panel"><div className="panel-heading"><div><div className="eyebrow">SIMULATION REPLAY</div><h2>Environment <span>{result.grid.rows} × {result.grid.cols}</span></h2></div><div className="legend"><span><i className="legend-bot"/> Benign</span><span><i className="legend-bad"/> Malicious !</span><span><i className="legend-target"/> Target</span><span><i className="legend-guard"/> Guard cell</span></div></div>
              <div className="spectator-control"><label><input type="checkbox" checked={spectator} onChange={e=>setSpectator(e.target.checked)}/> Reveal target (spectator only)</label></div><Board result={result} current={current} reveal={reveal}/>
              {mobileRun && <div className="guard-score" aria-label="Observed perimeter occupancy"><span>BENIGN {replayGuards.length-replayMaliciousGuards}/{result.surrounding_cells.length}</span><span>MALICIOUS {replayMaliciousGuards}/{result.surrounding_cells.length}</span><strong>{breachSoFar?'BREACH RECORDED':'NO BREACH RECORDED'}</strong></div>}
            <div className="board-footer"><span>{spectator ? 'Spectator reveal only — robot knowledge unchanged' : reveal ? 'Target location visible in replay' : 'Target hidden until a genuine discovery message is delivered'}</span><span>{current.robots.length} ROBOTS</span></div>
            </section>
            <section className="panel peers-panel"><div className="panel-heading"><div><div className="eyebrow">NETWORK NODES</div><h2>Robot Status</h2></div><span className="pill">{current.robots.length} connected</span></div>
              <div className="robot-list">{current.robots.map(robot => <div className="robot-row" key={robot.id}><span className="avatar-frame"><Ghost id={robot.id} malicious={robot.malicious}/></span><div className="robot-name"><strong>{robot.id} {robot.malicious && <em>MALICIOUS</em>}</strong><small>Position ({robot.position.join(', ')})</small></div><span className="robot-state">{complete ? (result.final_robots.find(r => r.id === robot.id)?.status === 'COMPLETED' && !result.final_robots.find(r => r.id === robot.id)?.assigned_position && ['A','B','C'].includes(result.case) && result.note.startsWith('Configurable') ? 'STANDBY' : result.final_robots.find(r => r.id === robot.id)?.status || '—') : 'ACTIVE'}</span></div>)}</div>
              <div className="peer-note">Robot status labels are final-state values only at the end of replay; intermediate status transitions are not present in the event API.</div>
            </section>
          </div>
          <section className="panel playback-panel"><div className="panel-heading"><div><div className="eyebrow">TIMELINE CONTROLS</div><h2>Playback</h2></div><span className="timeline-index">RECORDED EVENT {cursor.toLocaleString()} / {max.toLocaleString()}</span></div>
            <input className="timeline-slider" aria-label="Replay event" type="range" min="0" max={max} value={cursor} onChange={e => {setPlaying(false);const n=Number(e.target.value);setCursor(n);playbackTime.current=n?result.timeline[n-1].time:0;}} />
            <div className="controls"><div className="control-buttons"><button type="button" className="icon-button" title="Restart replay" aria-label="Restart replay" onClick={() => {setCursor(0);playbackTime.current=0;setPlaying(false);}}><Icon kind="restart"/></button><button type="button" className="play-button" onClick={() => {if(cursor >= max){setCursor(0);playbackTime.current=0;}else{playbackTime.current=cursor?result.timeline[cursor-1].time:0;}setPlaying(!playing);}} aria-label={playing ? 'Pause playback' : 'Play playback'}><Icon kind={playing ? 'pause' : 'play'}/>{playing ? 'Pause' : 'Play'}</button><button type="button" className="icon-button" title="Next event" aria-label="Next event" onClick={() => {setPlaying(false);const n=Math.min(max,cursor+1);setCursor(n);playbackTime.current=n?result.timeline[n-1].time:0;}}><Icon kind="step"/></button><button type="button" className="editor-button" onClick={()=>{setPlaying(false);setCursor(max);playbackTime.current=result.timeline[max-1]?.time||0;}}>End</button></div><div className="speed-controls"><span>PLAYBACK SPEED</span><select aria-label="Playback speed" value={speed} onChange={e => setSpeed(Number(e.target.value))}>{SPEEDS.map(s => <option value={s} key={s}>{s}×</option>)}</select></div></div>
          </section>
          <div className="bottom-grid">
            <section className="panel events-panel"><div className="panel-heading"><div><div className="eyebrow">COMMUNICATION</div><h2>Message Log</h2></div><select className="type-select" aria-label="Message type filter" value={messageFilter} onChange={e => setMessageFilter(e.target.value)}>{messageTypes.map(type => <option value={type} key={type}>{type === 'ALL' ? 'All message types' : type}</option>)}</select></div>
              <div className="event-list" aria-live="off">{visibleMessages.length ? visibleMessages.map(event => <div className="event-row" key={event.index}><span className="event-time">{formatClock(event.time)}</span><div><strong>{event.message_type}</strong><small>{event.sender} → {event.receiver}</small></div><span className="event-index">#{event.index}</span></div>) : <div className="empty-events">No messages delivered at this point in playback.</div>}</div>
            </section>
            <section className="panel summary-panel"><div className="panel-heading"><div><div className="eyebrow">EXPERIMENT DETAILS</div><h2>Run Summary</h2></div></div>
              {!complete ? <div className="summary-note">Final outcome and run metrics are shown after replay. These are recorded results, not predictions made by the robots.</div> : <>
              <div className="summary-rows"><div><span>Case</span><strong>{result.case}</strong></div><div><span>Simulation status</span><strong>{result.status}</strong></div><div><span>Target surrounded</span><strong>{result.surrounded ? 'Yes' : 'No'}</strong></div><div><span>Events processed</span><strong>{result.events_processed?.toLocaleString()}</strong></div><div><span>Final movement count</span><strong>{result.metrics?.moves ?? result.metrics?.defender_moves ?? '—'}</strong></div><div><span>Reported message count</span><strong>{result.metrics?.messages ?? '—'}</strong></div></div>
              {result.case === 'D2' && <div className="summary-rows"><div><span>Certified plan</span><strong>{result.metrics.certified ? 'Yes' : 'No'}</strong></div><div><span>Quorum</span><strong>{result.metrics.quorum}</strong></div><div><span>Moves after commitment</span><strong>{result.metrics.post_commit_moves}</strong></div><div><span>Conflicting authorizations</span><strong>{result.metrics.authorization_conflicts}</strong></div><div><span>Physical denials</span><strong>{result.metrics.move_denials}</strong></div><div><span>Early intrusion observed</span><strong>{result.metrics.attacker_reached_neighbor ? 'Yes' : 'No'}</strong></div>{result.metrics.attacker_moves===undefined && <div><span>Post-defense attempts blocked</span><strong>{result.metrics.post_defense_attempts_blocked}</strong></div>}{result.metrics.attacker_moves!==undefined && <><div><span>Malicious moves</span><strong>{result.metrics.attacker_moves}</strong></div><div><span>Malicious guard-entry denials</span><strong>{result.metrics.attacker_guard_denials}</strong></div><div><span>Malicious guard cells</span><strong>{result.metrics.attacker_guard_cells} / {result.surrounding_cells.length}</strong></div><div><span>Fault bound / actual attackers</span><strong>{result.metrics.f} / {result.metrics.actual_byzantine}</strong></div><div><span>Full takeover</span><strong>{result.metrics.full_takeover?'Yes':'No'}</strong></div>{result.metrics.termination_reason && <><div><span>First breach (simulation time)</span><strong>{result.metrics.first_breach_time==null?'None':formatClock(result.metrics.first_breach_time)}</strong></div><div><span>Benign guard cells</span><strong>{result.metrics.benign_guard_cells} / {result.surrounding_cells.length}</strong></div><div><span>Occupied guard cells</span><strong>{result.metrics.occupied_guard_cells} / {result.surrounding_cells.length}</strong></div><div><span>Termination reason</span><strong>{result.metrics.termination_reason}</strong></div></>}</>}</div>}
              <div className="summary-note">{result.note}</div>
              {result.events_truncated && <div className="notice error">The event trace was truncated; replay does not contain every processed event.</div>}
              </>}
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
