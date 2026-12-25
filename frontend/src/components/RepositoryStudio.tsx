import { useEffect, useState } from 'react';
import { ArrowRight, CheckCircle2, CircleDashed, Download, FileCode2, GitPullRequest, Play, Search, ShieldCheck, Terminal, XCircle } from 'lucide-react';
import { api, type Snapshot, type SoftwareTrial } from '../api';
import type { RunSummary, LogEntryEvent } from '../types';
import './repository.css';

function Code({text}:{text:string}){
  return <pre className="sourceLines">{text.split('\n').map((line,i)=>
    <div key={i} className={line.startsWith('+')?'insert':line.startsWith('-')?'remove':''}>
      <span className="lineNo">{i+1}</span>{line.split(/(\b(?:return|if|else|import|from|def|class|True|False|None|assert|for|in)\b)/g)
        .map((s,j)=>j%2?<b key={j}>{s}</b>:s)}
    </div>)}</pre>
}

export function RepositoryStudio({run,events,onStart,ready,onWorld}:{
  run:RunSummary|null; events:LogEntryEvent[];onStart:(run:RunSummary)=>void;ready:boolean;onWorld:()=>void
}){
  const [catalog,setCatalog]=useState<Awaited<ReturnType<typeof api.repositories>>>(),
    [key,select]=useState('discount'),[busy,setBusy]=useState(false),[err,report]=useState(''),
    [snapshot,load]=useState<Snapshot>(),[path,open]=useState(''),[filter,search]=useState(''),
    [tab,view]=useState('Changes'),[q,find]=useState(''),[seconds,setSeconds]=useState(300),[tools,setTools]=useState(40);
  const active=run?.domain==='repository_maintenance_v1'?run:null;
  const checks=events.filter(e=>e.event_type==='repository_check');
  const patches=events.filter(e=>e.event_type==='candidate_published');
  const graph=events.find(e=>e.event_type==='repository_index')?.payload;
  const ranked=(graph?.ranked??[]) as string[];
  const imports=(graph?.graph??{}) as Record<string,{dependencies:string[];test:boolean}>;
  const [form,toggle]=useState(!active);
  useEffect(()=>{let mounted=true;api.repositories().then(x=>{if(mounted)setCatalog(x)}).catch(e=>report(e.message));return()=>{mounted=false}},[]);
  useEffect(()=>{if(!active)return;let valid=true;
    api.repository(active.run_id).then(x=>{if(valid)load(x)}).catch(e=>{if(valid){load(undefined);report(e.message)}});
    return()=>{valid=false}
  },[active?.run_id,active?.run_status,patches.length,checks.length]);
  const item=catalog?.items.find(x=>x.key===key);
  const changed=Object.keys(snapshot?.candidate??{}).filter(k=>snapshot?.candidate[k]!==snapshot?.baseline[k]);
  const file=path||changed[0]||ranked[0]||Object.keys(snapshot?.baseline??{})[0];
  async function start(){
    if(!item)return;
    setBusy(true);report('');
    try{onStart(await api.launchRepair(key,item.issue,seconds,tools))}
    catch(e){report(String(e))}finally{setBusy(false)}
  }
  return <section className="repo">
    {err&&<p role="alert">{err}</p>}
    {form&&<div className="panel launchRepo">
      <div className="repoLabel"><GitPullRequest/> Python maintenance · Live inference</div>
      <div className="repoLine">
        <label>Authorized repository<select className="field" value={key} onChange={e=>select(e.target.value)}>
          {catalog?.items.map(x=><option key={x.key} value={x.key}>{x.key} · {x.difficulty}</option>)}
        </select></label>
        <label>Model<span>qwen2.5:7b · {ready?'available':'offline'}</span></label>
        <label>Environment<span>{!catalog?'Checking Docker…':catalog.image?'Docker · pinned image':'Docker runner unavailable'}</span></label>
        <button className="btn primary" disabled={!item||!ready||!catalog?.image||busy} onClick={start}><Play/> {busy?'Starting…':'Start repair'}</button>
      </div>
      <h2>{item?.issue}</h2>
      <p>Reproduce {item?.target}, then pass targeted, regression and private checks. Tests are read-only.</p>
      <details><summary>Local import and budgets</summary>
        <p>Stage a local folder with its issue and independent suite via scripts/repository_task.py, then refresh. Only staged snapshots and built-in cases are available here.</p>
        <div className="repoLine"><label>Seconds<input className="field" type="number" min="30" max="900" value={seconds} onChange={e=>setSeconds(+e.target.value)}/></label>
        <label>Tool limit<input className="field" type="number" min="6" max="80" value={tools} onChange={e=>setTools(+e.target.value)}/></label></div>
      </details>
    </div>}
    {active&&<>
      <header className="repoLine"><div><div className="repoLabel"><GitPullRequest/> {active.run_status} · {active.model_name} · {active.total_tool_calls} tools</div>
        <h2>{active.user_goal}</h2></div>
        <button className="btn" onClick={()=>toggle(!form)}>{form?'Hide setup':'New repair'}</button>
        <button className="btn" onClick={onWorld}>Agent World <ArrowRight/></button></header>
      <div className="repoFlow">{['baseline','target','regression','private'].map((phase,i)=>{
        const result=checks.filter(x=>x.payload.phase===phase && (i===0||x.seq>(patches.at(-1)?.seq??0))).at(-1)?.payload;
        const pass=i===0?['test failure','assertion failure'].includes(String(result?.outcome)):result?.outcome==='pass';
        return <div key={phase} className={!result?'':pass?'pass':'fail'}>
          {!result?<CircleDashed/>:pass?<CheckCircle2/>:<XCircle/>}
          <span>{['Reproduction','Targeted tests','Regression','Private acceptance'][i]}<strong>{!result?(['running','queued'].includes(active.run_status)?'Pending':'Not reached'):pass?(i?'Passed':'Reproduced'):'Rejected'}</strong></span>
        </div>
      })}</div>
      {events.some(e=>e.event_type==='repair_revision')&&<details className="panel repoProof">
        <summary>Revised repair plans</summary>
        {events.filter(e=>e.event_type==='repair_revision').map(e=>{
          const a=e.payload.amendment as {change:string;preserve:string;files:string[]};
          return <div key={e.seq}><b>#{e.seq} / {a.files.join(', ')}</b><p>{a.change}</p><p>Preserve {a.preserve}</p></div>
        })}
      </details>}
      <div className="repoGrid">
        <aside><label className="repoLine"><Search/><input aria-label="Find source" placeholder="Find a file" value={filter} onChange={e=>search(e.target.value)}/></label>
          {Object.keys(snapshot?.baseline??{}).filter(k=>k.toLowerCase().includes(filter.toLowerCase())).map(k=>
            <button key={k} aria-pressed={file===k} onClick={()=>{open(k);view(snapshot?.candidate[k]?'Candidate':'Baseline')}}>
              <FileCode2/>{k}{changed.includes(k)?<em>M</em>:ranked.slice(0,2).includes(k)?<em>•</em>:null}
            </button>)}
          <small>• Ranked by issue relevance<br/>M Modified source</small>
        </aside>
        <article>
          <nav>{['Changes','Baseline','Candidate','Imports','Evidence'].map(t=><button key={t} aria-pressed={tab===t} onClick={()=>view(t)}>{t}</button>)}</nav>
          {tab==='Changes'&&<>
            <div className="repoLine strip"><span>{changed.length} changed · {patches.length} published</span>
              {snapshot?.verified&&<a className="pass" download="verified.patch" href={'data:text/plain;charset=utf-8,'+encodeURIComponent(snapshot.patch)}><Download/> Verified patch</a>}</div>
            {snapshot?.patch?<Code text={snapshot.patch}/>:<p>Awaiting an applicable patch. Rejected edits leave the baseline intact.</p>}
            {patches.slice(0,-1).map((e,i)=><details key={e.seq}><summary>Earlier candidate {i+1}</summary><Code text={String(e.payload.diff)}/></details>)}
          </>}
          {(tab==='Baseline'||tab==='Candidate')&&<><div className="strip">{file}</div><Code text={(tab==='Baseline'?snapshot?.baseline:snapshot?.candidate)?.[file]??'No source available'}/></>}
          {tab==='Imports'&&<div className="links"><p>Local imports parsed from Python source</p>{Object.entries(imports).map(([k,v])=>
            <div key={k}><button onClick={()=>{open(k);view('Baseline')}}>{k}</button>{v.dependencies.length?<ArrowRight/>:null}
              {v.dependencies.map(dep=><button key={dep} onClick={()=>{open(dep);view('Baseline')}}>{dep}</button>)}</div>)}</div>}
          {tab==='Evidence'&&<div className="repoProof">
            <h2><ShieldCheck/> {snapshot?.verified?'Original contract verified':'No verified delivery'}</h2>
            <p>{active.user_goal}</p>
            {['contract','image','snapshot','patch'].map(k=><div key={k}><strong>{k}</strong><code>{String((k==='patch'?patches:checks).at(-1)?.payload[k]??'Pending')}</code></div>)}
            {events.filter(e=>['verification_completed','replan_applied','goal_verification_completed'].includes(e.event_type)).map(e=>
              <p key={e.seq}>#{e.seq} {String(e.payload.summary??('Preserved '+String(e.payload.preserved_subtask_ids)))}</p>)}
          </div>}
        </article>
      </div>
      <div className="panel consoleRepo"><div className="repoLine"><h3><Terminal/> Docker checks · {['running','queued'].includes(active.run_status)?'Live':'Recorded run'}</h3>
        <input aria-label="Filter output" className="field" value={q} onChange={e=>find(e.target.value)} placeholder="Filter output"/></div>
        {checks.filter(e=>JSON.stringify(e.payload).toLowerCase().includes(q.toLowerCase())).map(e=>{
          const r=e.payload;
          return <details key={e.seq}><summary>#{e.seq}　{String(r.phase)}　{String(r.command)}　·　{String(r.outcome)}　·　{String(r.duration_seconds)}s</summary>
            <p>{String(r.cwd)} · Exit {String(r.exit_code)} · {String(r.start)} → {e.timestamp} {r.truncated_output?'· Truncated':''}</p>
            {r.phase!=='private'&&<pre>{String(r.stdout)}{String(r.stderr)}</pre>}</details>
        })}
      </div>
    </>}
  </section>
}

export function SoftwareResearch(){
  const [rows,set]=useState<SoftwareTrial[]>([]),[difficulty,filter]=useState('all'),[error,fail]=useState('');
  useEffect(()=>{api.softwareTrials().then(set).catch(e=>fail(e.message))},[]);
  const subset=rows.filter(r=>difficulty==='all'||r.difficulty===difficulty);
  const arms=['L','E','A','B','C','D'].map(id=>{
    const trials=subset.filter(r=>r.configuration===id);
    return {id,n:trials.length,accepted:trials.filter(r=>r.verified).length,
      time:trials.reduce((s,r)=>s+r.seconds,0),repeated:trials.reduce((s,r)=>s+r.repeated,0)};
  }).filter(a=>a.n>0);
  return <details className="panel repo researchRepo" open><summary>Live software maintenance · {rows.length} trials</summary>
    <p>{error||'Qwen 2.5 7B · Docker · Single trials. Different case counts limit comparison. L retries on targeted feedback, A is a single proposal, B retries after full verification, C repeats the plan, D preserves work and E adds adaptive recovery.'}</p>
    <div className="repoLine"><select className="field" aria-label="Difficulty" value={difficulty} onChange={e=>filter(e.target.value)}>
      {['all',...new Set(rows.map(r=>r.difficulty))].map(d=><option key={d}>{d}</option>)}</select>
      <a className="btn" download="software-trials.json" href={'data:application/json,'+encodeURIComponent(JSON.stringify(subset))}><Download/> Export JSON</a></div>
    <div className="armStats">{arms.map(a=><div key={a.id}>
      <b>{a.id}</b><span><strong>{a.accepted} / {a.n}</strong> verified</span>
      <meter min={0} max={a.n} value={a.accepted} aria-label={a.id+' verified'}/>
      <small>{(a.time/a.n).toFixed(1)} s per trial</small></div>)}</div>
    {rows.length===0&&!error&&<p>No recorded trials available.</p>}
    <div className="repoTable"><table><thead><tr>{['Trial','Outcome','Last check','Tools','Tokens','Runtime','Checks','Replans','Preserved','Repeated','In-loop rejections'].map(x=><th key={x}>{x}</th>)}</tr></thead>
      <tbody>{subset.map(r=><tr key={r.id}><td>{r.id}</td><td className={r.status==='completed'?'pass':'fail'}>{r.status}</td><td>{Object.entries(r.checks).at(-1)?.join(' / ')}</td><td>{r.tools}</td>
        <td>{r.prompt_tokens==null?'—':r.prompt_tokens+r.output_tokens}</td><td>{r.seconds}s</td><td>{r.verification_seconds}s</td><td>{r.replans}</td><td>{r.preserved}</td><td>{r.repeated}</td><td>{r.rejected_claims}</td></tr>)}</tbody></table></div>
  </details>
}
