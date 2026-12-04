// World coordinates in temple.glb. Place each point on the visitor side of its landmark.
export const encounterPoints = [
  { id: 1, name: '山門', anchor: 'temple_terrace_gate_apron', x: 25.2, z: 27.3, yaw: Math.PI / 2 },
  { id: 2, name: '溪橋', anchor: 'fenggan_deck_6', x: 29, z: 36.45, yaw: Math.PI },
  { id: 3, name: '溪岸', anchor: 'creek_surface', x: -14, z: 33.15, yaw: 0 },
  { id: 4, name: '池岸', anchor: 'pond_side_path_006', x: 2.8, z: 21.8, yaw: Math.PI },
  { id: 5, name: '池畔小徑', anchor: 'bell_tower_base', x: -9.4, z: 20.5, yaw: Math.PI * .72 },
  { id: 6, name: '殿前', anchor: 'main_hall_court_0', x: 2.4, z: -1.75, yaw: Math.PI * .84 },
  { id: 7, name: '廊院', anchor: 'rear_gallery_roof', x: -4.65, z: -13.32, yaw: Math.PI },
  { id: 8, name: '東廂', anchor: 'fangzhang_base', x: 13.3, z: 4.25, yaw: 0 },
  { id: 9, name: '古樹下', anchor: 'ancient_ginkgo_2_2', x: 10.8, z: 8.9, yaw: Math.PI / 4 },
  { id: 10, name: '塔林', anchor: 'sui_pagoda_retaining', x: -9.75, z: 30.65, yaw: Math.PI / 2 },
  { id: 11, name: '藏經閣前', anchor: 'library_base', x: -15.75, z: -8.03, yaw: 0 },
  { id: 12, name: '後院', anchor: 'temple_terrace_upper', x: 5.5, z: -20.45, yaw: Math.PI * .15 },
];

export function findEncounter(id) {
  return encounterPoints.find(point => String(point.id) === id) ?? null;
}

export function rollEncounter(random = Math.random) {
  if (random() >= .45) return null;
  return encounterPoints[Math.floor(random() * encounterPoints.length)];
}
