import type { HierarchyResponse } from '../types';
type Task = HierarchyResponse['requirements'][number];
export type Node = {
  id: string;
  title: string;
  status: string;
  kind: 'goal' | 'group' | 'task';
  parents: string[];
  task?: Task;
  x: number;
  y: number;
};
export function layout(
  goal: string,
  tasks: Task[],
  groups: HierarchyResponse['milestones'],
  folded: string[],
  vertical: boolean,
) {
  const nodes: Node[] = [
    { id: 'root', title: goal, status: 'objective', kind: 'goal', parents: [], x: 0, y: 0 },
  ];
  const owners = new Map(groups.flatMap((g) => g.subtask_ids.map((id) => [id, g.milestone_id] as const)));
  const collapsed = new Set(folded);
  for (const t of tasks) if (t.milestone_id) owners.set(t.subtask_id, t.milestone_id);
  const owner = (t: Task) => owners.get(t.subtask_id);
  const resolve = (id: string) => {
    const group = owners.get(id);
    return group && collapsed.has(group) ? group : id;
  };
  for (const g of groups)
    nodes.push({
      id: g.milestone_id,
      title: g.title,
      status: g.status,
      kind: 'group',
      parents: g.depends_on.length ? g.depends_on : ['root'],
      x: 0,
      y: 0,
    });
  for (const t of tasks) {
    const parent = owner(t);
    if (parent && collapsed.has(parent)) continue;
    const parents = [...new Set([...t.depends_on.map(resolve), ...(parent ? [parent] : [])])];
    nodes.push({
      id: t.subtask_id,
      title: t.title,
      status: t.status,
      kind: 'task',
      task: t,
      parents: parents.length ? parents : ['root'],
      x: 0,
      y: 0,
    });
  }
  const map = new Map(nodes.map((n) => [n.id, n]));
  // Kahn ordering avoids call stack overflow on long dependency chains.
  const children = new Map<string, Node[]>(),
    remaining = new Map<Node, number>();
  const queue: Node[] = [];
  for (const n of nodes) {
    const parents = n.parents.filter((id) => map.has(id));
    remaining.set(n, parents.length);
    if (!parents.length) queue.push(n);
    for (const id of parents) {
      if (!children.has(id)) children.set(id, []);
      children.get(id)!.push(n);
    }
  }
  const layers: Node[][] = [];
  for (let j = 0; j < queue.length; j++) {
    const n = queue[j];
    (layers[n.x] ??= []).push(n);
    for (const child of children.get(n.id) ?? []) {
      child.x = Math.max(child.x, n.x + 1);
      const degree = remaining.get(child)! - 1;
      remaining.set(child, degree);
      if (!degree) queue.push(child);
    }
  }
  const unresolved = nodes.filter((n) => remaining.get(n));
  if (unresolved.length) layers.push(unresolved);
  const height = layers.reduce((m, l) => Math.max(l.length, m), 1) * 174;
  layers.forEach((l, i) =>
    l.forEach((n, j) => {
      n.x = i * 322 + 20;
      n.y = (height - l.length * 174) / 2 + j * 174 + 16;
    }),
  );
  if (vertical) {
    for (const n of nodes) {
      const x = n.x;
      n.x = ((n.y - 16) / 174) * 286 + 15;
      n.y = ((x - 20) / 322) * 192 + 12;
    }
    return { nodes, map, width: (height / 174) * 286, height: layers.length * 192 - 26 };
  }
  return { nodes, map, width: layers.length * 322 - 26, height };
}
