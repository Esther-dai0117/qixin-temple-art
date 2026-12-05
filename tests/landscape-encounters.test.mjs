import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { registerHooks } from 'node:module';
import { test } from 'node:test';
import { encounterPoints, findEncounter, rollEncounter } from '../app/landscape-encounters.js';

test('the overview rolls once on a miss and chooses from all 12 points on a hit', () => {
  let calls = 0;
  assert.equal(rollEncounter(() => { calls++; return .45; }), null);
  assert.equal(calls, 1);
  for (const [index, point] of encounterPoints.entries()) {
    const rolls = [.449, (index + .5) / 12];
    assert.equal(rollEncounter(() => rolls.shift()), point);
    assert.equal(findEncounter(String(point.id)), point);
    assert.equal(rolls.length, 0);
  }
  assert.equal(new Set(encounterPoints.map(point => point.id)).size, 12);
  assert.equal(findEncounter('none'), null);
  assert.equal(findEncounter('13'), null);
});

test('the shipped temple model supports encounters and routes outside water and solid obstacles', async () => {
  const three = new URL('../app/lib/three.module.js', import.meta.url).href;
  const hooks = registerHooks({
    resolve(specifier, context, next) { return next(specifier === 'three' ? three : specifier, context); },
  });
  // This test needs mesh data, so the GLTF loader can skip decoding texture pixels.
  globalThis.self = globalThis;
  globalThis.createImageBitmap = async () => ({ width: 1, height: 1, close() {} });
  let THREE, GLTFLoader, readVisitorRoutes, createLayRitual, createTempleWeather;
  try {
    THREE = await import(three);
    ({ GLTFLoader } = await import('../app/lib/GLTFLoader.js'));
    ({ readVisitorRoutes } = await import('../app/visitor-routes.js'));
    ({ createLayRitual } = await import('../app/lay-ritual.js'));
    ({ createTempleWeather } = await import('../app/landscape-weather.js'));
  } finally {
    hooks.deregister();
  }
  const loader = new GLTFLoader();
  async function loadScene(path) {
    const glb = await readFile(new URL(path, import.meta.url));
    const buffer = glb.buffer.slice(glb.byteOffset, glb.byteOffset + glb.byteLength);
    return (await loader.parseAsync(buffer, '')).scene;
  }
  const scene = await loadScene('../out_temple/temple.glb');
  scene.updateMatrixWorld(true);

  const shrine = scene.getObjectByName('main_hall_shrine');
  assert.ok(shrine, 'main hall exports the shrine used in the ritual view');
  assert.ok(shrine.getObjectByName('shrine_glow')?.isPointLight, 'the shrine has its own warm light');
  for (const side of ['west','east']) {
    assert.ok(scene.getObjectByName(`hall_lantern_${side}_cap`), 'the stone lantern is part of the 3D scene');
  }
  const shrineOrigin = shrine.getWorldPosition(new THREE.Vector3());
  const hallSightline = new THREE.Raycaster(
    shrineOrigin.clone().add(new THREE.Vector3(0, 2.1, 3)),
    new THREE.Vector3(0, 0, -1));
  assert.match(hallSightline.intersectObject(shrine.parent)[0]?.object.name ?? '',
    /^shrine_(face|nose)$/, 'the central bay shows the statue from the approach');
  const bodhiCushion = scene.getObjectByName('bodhi_cushion');
  assert.ok(bodhiCushion, '古菩提: woven cushion is present in the courtyard');
  const ritual = createLayRitual(shrine,bodhiCushion);
  const ritualSeat = ritual.stage.getObjectByName(bodhiCushion.name);
  assert.equal(ritualSeat?.geometry,bodhiCushion.geometry,
    'seated ritual reuses the courtyard cushion geometry');
  assert.notEqual(ritualSeat,bodhiCushion);
  ritual.stage.updateMatrixWorld(true);
  const ritualShrine = ritual.stage.getObjectByName(shrine.name);
  const ritualSightline = new THREE.Raycaster(
    new THREE.Vector3(0, 2.24, -.5), new THREE.Vector3(0, 0, 1));
  assert.match(ritualSightline.intersectObject(ritualShrine)[0]?.object.name ?? '',
    /^shrine_(face|nose)$/, 'the ritual view faces the same model toward the cushions');
  assert.equal(ritual.mats.length, 5);
  const matFront = new THREE.Box3().setFromObject(ritual.mats[2]).min.z;
  for (const [role, height] of [['man',1.68],['woman',1.61]]) {
    const asset = `../characters/laypeople/3d/${role}`;
    const [standing, palms, kneeling] = await Promise.all(
      ['','-palms','-kneel'].map(pose => loadScene(asset+pose+'.glb')));
    const bounds = new THREE.Box3().setFromObject(standing);
    const scale = height/(bounds.max.y-bounds.min.y);
    palms.scale.setScalar(scale);
    ritual.place('palms',palms,2,false);
    ritual.stage.updateMatrixWorld(true);
    const palmsBounds = new THREE.Box3().setFromObject(palms,true);
    assert.ok(palmsBounds.max.z < matFront-.08, `${role}: standing figure clears the front of the mat`);
    assert.ok(Math.abs(palmsBounds.min.y) < .04, `${role}: standing feet touch the floor`);
    kneeling.scale.setScalar(scale);
    for (const [index, mat] of ritual.mats.entries()) {
      ritual.place('kneel',kneeling,index,false);
      ritual.stage.updateMatrixWorld(true);
      const matBounds = new THREE.Box3().setFromObject(mat);
      const kneelBounds = new THREE.Box3().setFromObject(kneeling,true);
      assert.ok(kneelBounds.intersectsBox(matBounds.clone().expandByScalar(.022)),
        `${role}: kneeling pose meets the selected mat ${index+1}`);
      assert.equal(ritual.figure.position.x,mat.position.x);
    }
  }
  for (const [room, focalPoint, surfacePoint] of [
    ['library','library_furnishings',[.36,1.33,-.52]],
    ['memorial_hall','memorial_table',[0,1.45,-.66]],
  ]) {
    const eye = scene.getObjectByName(`${room}_view_eye`)?.getWorldPosition(new THREE.Vector3());
    const subject = scene.getObjectByName(focalPoint);
    assert.ok(eye && subject && scene.getObjectByName(`${room}_view_target`), room);
    const point = scene.getObjectByName(room).localToWorld(new THREE.Vector3(...surfacePoint));
    const ray = new THREE.Raycaster(eye, point.sub(eye).normalize());
    assert.ok(ray.intersectObject(subject).length, `${room}: interior sits in front of its camera`);
    assert.match(ray.intersectObjects(scene.children)[0]?.object.name ?? '',
      new RegExp(`^${room.split('_')[0]}_(furnishings|table|lotus)`),
      `${room}: approach has a clear view into the room`);
  }

  const floors = [], solids = [], water = [];
  scene.traverse(object => {
    if (!object.isMesh) return;
    const { name } = object;
    if (/^(terrain|gate_base|main_hall_base|meditation_hall_base|memorial_hall_base|(?:fenggan_deck|approach_outer|approach_inner|pond_side_path|main_hall_approach|main_hall_court|rear_terrace_steps|meditation_hall_steps|memorial_hall_steps|visitor_path_[a-z]+)_\d+)$/.test(name) ||
        name.startsWith('temple_terrace_') && !/_(flags|retaining_courses)$/.test(name)) floors.push(object);
    if (/^(creek_surface|pond_water)$/.test(name)) water.push(object);
    if (/^(censer_|temple_bell|bell_striker|sui_tier_|gate_leaf_board_|hall_lantern_|.*_(wall|pier|col\d)|(?:fenggan|pond)_(rail|post)|pond_(long|end)_(rail|post))/.test(name)) {
      solids.push({ name, bounds: new THREE.Box3().setFromObject(object) });
    }
  });
  const ray = new THREE.Raycaster(new THREE.Vector3(), new THREE.Vector3(0, -1, 0));
  const height = (x,z,meshes) => {
    ray.ray.origin.set(x,40,z);
    return ray.intersectObjects(meshes,false)[0]?.point.y;
  };
  const cushionOrigin = bodhiCushion.getWorldPosition(new THREE.Vector3());
  assert.ok(Math.abs(height(cushionOrigin.x,cushionOrigin.z,floors)-cushionOrigin.y) < .02,
    '古菩提: the woven cushion rests directly on the stone terrace');
  const striker = scene.getObjectByName('bell_striker');
  assert.ok(striker?.getObjectByName('bell_striker_bar') &&
    striker.getObjectByName('bell_striker_rope_0') &&
    striker.getObjectByName('bell_striker_rope_1'), '鐘亭: both ropes and the wood move together');
  for (const point of encounterPoints) {
    const { name,x,z,anchor } = point;
    assert.ok(scene.getObjectByName(anchor), `${name}: landmark`);
    const y = height(x,z,floors);
    assert.ok(Number.isFinite(y), `${name}: standing surface`);
    for (const [dx,dz] of [[.19,.13],[.19,-.13],[-.19,.13],[-.19,-.13],[0,0]]) {
      const footY = height(x+dx,z+dz,floors);
      assert.ok(Math.abs(footY - y) <= .14, `${name}: landing height ${JSON.stringify({ y, footY, dx, dz })}`);
      assert.ok((height(x+dx,z+dz,water) ?? -Infinity) < footY - .035, `${name}: water at foot height`);
    }
    const standing = new THREE.Box3(new THREE.Vector3(x-.21,y+.1,z-.21), new THREE.Vector3(x+.21,y+1.68,z+.21));
    const collisions = solids.filter(({bounds}) => standing.intersectsBox(bounds)).map(({name}) => name);
    assert.deepEqual(collisions, [], `${name}: body clearance`);
  }

  const network = readVisitorRoutes(scene);
  const pondWater = scene.getObjectByName('pond_water');
  const pondCenter = pondWater.getWorldPosition(new THREE.Vector3());
  const pondStop = network.position('pond');
  const poolRailing = scene.getObjectsByProperty('isMesh',true)
    .filter(({name}) => /^pond_(long|end)_(post|rail|coping)|^pond_post_caps$/.test(name));
  assert.ok(pondWater.material.transparent, 'pond surface shows the stone bed');
  for (const eyeHeight of [1.46,1.53]) {
    const eye = pondStop.clone();
    eye.y = height(eye.x,eye.z,floors) + eyeHeight;
    const towardWater = pondCenter.clone().sub(eye);
    const view = new THREE.Raycaster(eye,towardWater.normalize());
    assert.equal(view.intersectObjects([pondWater,...poolRailing],false)[0]?.object,
      pondWater, 'visitor sees the open water over the rails from the pool stop');
  }
  const stops = ['gate','pond','bell','main','meditation','library','memorial'];
  const sampled = new Set();
  for (const from of stops) for (const to of stops) {
    const points = network.plan(from,to);
    assert.ok(points?.length, `${from} → ${to}: connected`);
    assert.deepEqual(points, [...network.plan(to,from)].reverse(), `${from} → ${to}: reversible`);
    assert.deepEqual(points[0], network.position(from), `${from} → ${to}: start anchor`);
    assert.deepEqual(points.at(-1), network.position(to), `${from} → ${to}: arrive at destination anchor`);
    for (let index = 1; index < points.length; index++) {
      const a = points[index - 1], b = points[index];
      const key = [a.toArray().join(','), b.toArray().join(',')].sort().join(':');
      if (sampled.has(key)) continue;
      sampled.add(key);
      const count = Math.ceil(Math.hypot(b.x-a.x,b.z-a.z) / .18);
      let previous;
      for (let step = 0; step <= count; step++) {
        const { x,z } = a.clone().lerp(b,step/count);
        const y = height(x,z,floors);
        const label = `${from} → ${to} (${x.toFixed(2)}, ${z.toFixed(2)})`;
        assert.ok(Number.isFinite(y), `${label}: walkable surface`);
        assert.ok(previous === undefined || Math.abs(y-previous) < .27, `${label}: cliff from ${previous} to ${y}`);
        assert.ok((height(x,z,water) ?? -Infinity) < y-.035, `${label}: route crosses water`);
        const torso = new THREE.Box3(new THREE.Vector3(x-.21,y+.28,z-.21),new THREE.Vector3(x+.21,y+1.65,z+.21));
        const collisions = solids.filter(({bounds}) => torso.intersectsBox(bounds)).map(({name}) => name);
        assert.deepEqual(collisions, [], `${label}: walking clearance`);
        previous = y;
      }
    }
  }

  const paving = new THREE.Mesh(new THREE.PlaneGeometry(), new THREE.MeshStandardMaterial());
  paving.material.name = 'M_forecourt_stone';
  paving.name = 'temple_terrace_test_flags';
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(), paving.material);
  wall.name = 'temple_terrace_test_retaining_courses';
  const model = new THREE.Group();
  model.add(paving,wall);
  const weather = createTempleWeather(new THREE.Scene(),model,undefined,{ dampCourts: true });
  weather.setWeather('sunny');
  assert.ok(paving.material.envMap?.isDataTexture, 'damp autumn court reflects a little sky even after rain stops');
  assert.equal(paving.material.envMapIntensity, .25);
  weather.setWeather('rain');
  const rainSky = paving.material.envMap;
  assert.ok(rainSky?.isDataTexture, 'wet paving reflects overcast sky without downloading an image');
  assert.equal(paving.material.envMapIntensity, .72);
  assert.equal(wall.material.envMap, null, 'stone on the retaining face stays matte');
  weather.setWeather('snow');
  assert.equal(paving.material.envMap, null);
  weather.setWeather('rain');
  assert.equal(paving.material.envMap,rainSky, 'brightening can be reapplied without recreating the texture');
  weather.setWeather('sunny');
  assert.equal(paving.material.roughness,1);
});
