import { Vector3 } from 'three';

export function readVisitorRoutes(temple) {
  const graph = new Map();
  const branches = temple.getObjectByName('visitor_routes')?.children ?? [];
  function addEdge(from, to, points) {
    if (!graph.has(from)) graph.set(from, []);
    graph.get(from).push({ to, points });
  }
  for (const branch of branches) {
    const match = /^guide_([a-z]+)_([a-z]+)$/.exec(branch.name);
    if (!match) continue;
    const [, start, end] = match;
    const points = [...branch.children].sort((a,b) => a.name.localeCompare(b.name))
      .map(node => node.getWorldPosition(new Vector3()));
    if (points.length < 2) continue;
    addEdge(start,end,points);
    addEdge(end,start,[...points].reverse());
  }

  function position(key) {
    return graph.get(key)?.[0]?.points[0] ?? null;
  }

  function plan(start, end) {
    if (!graph.has(start) || !graph.has(end)) return null;
    if (start === end) return [position(start)];
    const queue = [{ key: start, points: [] }];
    const visited = new Set([start]);
    for (const { key, points } of queue) {
      for (const edge of graph.get(key)) {
        if (visited.has(edge.to)) continue;
        const route = [...points, ...edge.points.slice(points.length ? 1 : 0)];
        if (edge.to === end) return route;
        visited.add(edge.to);
        queue.push({ key: edge.to, points: route });
      }
    }
    return null;
  }

  return { position, plan };
}
