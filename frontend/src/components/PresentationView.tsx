import { ArrowRight, GitBranch, ShieldCheck } from 'lucide-react';
import type { DerivedRunProjection } from '../state/eventReducer';
import type { RunDetailResponse, VerificationReportResponse } from '../types';
import { Status, mode } from './common';

// The projector shares the world's cursor and controls. Keep run-level results
// in a separately labelled section so they cannot be mistaken for replay data.
export function PresentationView({
  runDetail,
  verification,
  projection,
  onOpen,
}: {
  runDetail: RunDetailResponse;
  verification: VerificationReportResponse | null;
  projection: DerivedRunProjection;
  onOpen: (page: 'repository' | 'workflows' | 'recovery' | 'research') => void;
}) {
  const { meta } = runDetail;
  const checks = projection.events.filter((e) => e.event_type === 'verification_completed');
  const goal = verification?.goal_verification?.verification;
  return (
    <section className="panel stack">
      <div className="row">
        <h2>Latest run snapshot</h2>
        <span className="line">
          {mode(meta)}
          <Status value={meta.run_status} />
        </span>
      </div>
      <p>{meta.user_goal}</p>
      {meta.domain==='repository_maintenance_v1' && <>
        <div className="repoFlow">{['baseline','target','regression','private'].map(phase=>{
          const evidence=projection.events.filter(e=>e.event_type==='repository_check' && e.payload.phase===phase).at(-1);
          return <div key={phase}><span>{phase}<strong>{String(evidence?.payload.outcome??'Pending')}</strong></span></div>
        })}</div>
        <button className="link" onClick={()=>onOpen('repository')}>Inspect source and changes <ArrowRight/></button>
      </>}
      <div className="figures">
        <div>
          <small>Verified requirements</small>
          <strong>
            {meta.verified_requirements} / {meta.total_requirements}
          </strong>
        </div>
        <div>
          <small>Rejected attempts</small>
          <strong>
            {checks.filter((e) => e.payload.passed === false).length} / {checks.length}
          </strong>
        </div>
        <div>
          <small>Retries</small>
          <strong>{projection.retryCount}</strong>
        </div>
        <div>
          <small>Plan version</small>
          <strong>{meta.plan_version}</strong>
        </div>
      </div>
      {goal && (
        <p className="line">
          <ShieldCheck className={goal.passed ? 'good' : 'bad'} />
          {goal.summary}
        </p>
      )}
      <div className="line">
        <button className="link" onClick={() => onOpen('workflows')}>
          <GitBranch />
          Plan revisions
        </button>
        <button className="link" onClick={() => onOpen('recovery')}>
          Recovery timeline <ArrowRight />
        </button>
        <button className="link" onClick={() => onOpen('research')}>
          Research Lab <ArrowRight />
        </button>
      </div>
    </section>
  );
}
