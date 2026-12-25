import { expect, it } from 'vitest';
import { INITIAL_PROJECTION, reduceRunEvents } from './eventReducer';

it('keeps candidate submission untrusted and reorders retransmitted repository checks', () => {
  const event = (seq:number,event_type:string,payload:Record<string,unknown>)=>({
    seq,event_type,payload,task_id:'repair',timestamp:'2026-12-25T00:00:00Z'
  });
  const candidate = event(1,'candidate_published',{});
  const check = event(2,'repository_check',{phase:'private',outcome:'private rejection'});
  const state = reduceRunEvents(INITIAL_PROJECTION,[check,candidate,check]);
  expect(state.animationSteps.map(x=>x.packageKind)).toEqual(['untrusted_folder','rejected_folder']);
  expect(state.terminalStatus).not.toBe('completed');
  expect(reduceRunEvents(state,[candidate])).toBe(state);
});
