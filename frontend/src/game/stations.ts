import type { WorkstationId } from '../types';
export type Point = [number, number];
export const W = 1200,
  H = 770;
function station(label: string, color: string, x: number, y: number, responsibility: string, gate: Point) {
  return { label, color, x, y, responsibility, gate };
}
export const STATIONS = {
  orchestrator: station(
    'Orchestrator',
    '#ff915c',
    600,
    200,
    'Coordinates the goal contract, execution and budgets.',
    [600, 305],
  ),
  planner: station(
    'Planner',
    '#68adff',
    320,
    315,
    'Builds a dependency plan with testable requirements.',
    [450, 380],
  ),
  executor: station(
    'Executor',
    '#b695ff',
    880,
    315,
    'Uses workspace tools. Outputs await independent checks.',
    [750, 380],
  ),
  recovery: station(
    'Recovery',
    '#ffc05c',
    320,
    517,
    'Classifies failures and directs retries and selective replanning.',
    [450, 432],
  ),
  verifier: station(
    'Verifier',
    '#64efac',
    880,
    517,
    'Checks results independently against acceptance criteria.',
    [750, 432],
  ),
  state_store: station(
    'Archivist',
    '#41e1d6',
    600,
    640,
    'Stores evidence, memory and durable checkpoints.',
    [600, 507],
  ),
  budget: station('Budget', '#ffbb63', 126, 407, 'Limits rounds, tool calls and replanning.', [230, 405]),
  audit_log: station('Audit log', '#b0c1d8', 1074, 407, 'Records the ordered execution stream.', [970, 405]),
};
export const roles = (Object.keys(STATIONS) as WorkstationId[]).slice(0, 6);
export const hub: Point = [600, 406];
export function route(from: WorkstationId, to: WorkstationId): Point[] {
  const a = STATIONS[from],
    b = STATIONS[to];
  if (a === b) return [[a.x, a.y]];
  return [[a.x, a.y], a.gate, hub, b.gate, [b.x, b.y]];
}
