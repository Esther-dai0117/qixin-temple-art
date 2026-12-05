import * as THREE from 'three';
import { OrbitControls } from 'three/addons/OrbitControls.js';
import { GLTFLoader } from 'three/addons/GLTFLoader.js';
import { ElderGait } from './elder-gait.js';
import { createLayRitual } from './lay-ritual.js';
import { playTempleBell, setupTempleVisits } from './temple-visits.js';
import { encounterPoints, findEncounter, rollEncounter } from './landscape-encounters.js';
import { createTempleWeather } from './landscape-weather.js';
import { createPondDetails } from './landscape-pond.js';
import { readVisitorRoutes } from './visitor-routes.js';

const canvas = document.querySelector('canvas');
const status = document.getElementById('status');
const overview = document.getElementById('overview');
const forecourt = document.getElementById('forecourt');
const walk = document.getElementById('walk');
const skipWalk = document.getElementById('skip-walk');
const walkCamera = document.getElementById('walk-camera');
const walker = document.getElementById('walker');
const speed = document.getElementById('speed');
const incense = document.getElementById('incense');
const encounter = document.getElementById('encounter');
const meetElder = document.getElementById('meet-elder');
const ritualControls = document.getElementById('ritual-controls');
const mat = document.getElementById('mat');
const kneelConfirm = document.getElementById('kneel-confirm');
const ritualAngle = document.getElementById('ritual-angle');
const sitMinutes = document.getElementById('sit-minutes');
const sitStart = document.getElementById('sit-start');
const sitCancel = document.getElementById('sit-cancel');
const sitSave = document.getElementById('sit-save');
const sitTimer = document.getElementById('sit-timer');
const destination = document.getElementById('destination');
const avatarLabel = document.getElementById('avatar-label');
const editAvatarName = document.getElementById('edit-avatar-name');

async function start() {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, matchMedia('(pointer:coarse)').matches ? 1.25 : 1.5));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#bbbfa9');
  const camera = new THREE.PerspectiveCamera(43, 1, .12, 320);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.maxPolarAngle = Math.PI * .49;
  controls.minDistance = 2;
  controls.maxDistance = 235;

  const fill = new THREE.HemisphereLight(0xf7e4c3, 0x66523e, 2.25);
  const sun = new THREE.DirectionalLight(0xffe2bb, 2.3);
  const roomFill = new THREE.PointLight(0xffdfb3, 8.5, 6.2);
  roomFill.visible = false;
  let roomLit = false;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8, near: .5, far: 40 });
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.normalBias = .032;
  scene.add(fill, sun, sun.target, roomFill);
  sun.position.set(-30, 40, 30);

  const loader = new GLTFLoader();
  function loadModel(url) {
    const embedded = document.getElementById(url);
    if (!embedded) return loader.loadAsync(url);
    const bytes = typeof Uint8Array.fromBase64 === 'function'
      ? Uint8Array.fromBase64(embedded.textContent)
      : Uint8Array.from(atob(embedded.textContent), char => char.charCodeAt(0));
    return loader.parseAsync(bytes.buffer, '');
  }
  const { scene: temple } = await loadModel('../out_temple/temple.glb');
  scene.add(temple);
  temple.updateMatrixWorld(true);
  const visitorRoutes = readVisitorRoutes(temple);
  const pondDetails = createPondDetails(temple);
  for (const light of temple.getObjectsByProperty('isLight', true)) {
    light.visible = light.name === 'shrine_glow';
    if (light.visible) {
      // Blender's photometric export is much brighter than the tour's local lights.
      light.intensity = 6;
      light.distance = 4.5;
    }
  }

  // ============================================================
  // 四季（#15）：按月份自動選季，替換葉子材質顏色。
  // 春嫩綠、夏濃綠、秋銀杏轉金楓葉轉紅、冬闊葉枯褐松竹留青。
  // 可用 ?season=spring|summer|autumn|winter 強制指定，便於驗收。
  // ============================================================
  const SEASON_PALETTES = {
    spring: {
      background: '#bfc7ab',
      groundTint: [1.05, 1.06, 0.95],
      bamboo_leaf: '#7fa05a',
      pine: ['#2f5138', '#4f7040', '#72914f', '#93a65f'],
      ginkgo: ['#7d8a3e', '#a4a64c', '#bfb25a', '#d8c26c'],
      metasequoia: ['#51613b', '#788a52', '#93a05a', '#b0b367'],
      understory: ['#3d5a3a', '#5f7d4d', '#7f9858', '#94a864',
                   '#77883f', '#a59a45', '#c1ad52', '#d8bf63',
                   '#7b553a', '#a06a48', '#ba7d4d', '#c9945c'],
    },
    summer: {
      background: '#aeb49a',
      groundTint: [0.90, 1.04, 0.98],
      bamboo_leaf: '#5f8450',
      pine: ['#24402f', '#3f6036', '#5c7f43', '#789650'],
      ginkgo: ['#6e8439', '#8fa045', '#a8b150', '#c2bd60'],
      metasequoia: ['#465131', '#6a7d47', '#85924c', '#a0a45a'],
      understory: ['#2e4a30', '#4d6b42', '#6b8a4a', '#7f9a54',
                   '#5f7138', '#8a9340', '#a5a14a', '#b9ad56',
                   '#6a4a32', '#8b5c37', '#a56a3f', '#b9824b'],
    },
    autumn: {
      background: '#e7dfcc',
      groundTint: [1.19, 0.99, 0.81],
      bamboo_leaf: '#86a05c',
      pine: ['#2c4a36', '#48653d', '#648247', '#7d9253'],
      ginkgo: ['#b08b3a', '#cfae3f', '#e6c457', '#f2d878'],
      metasequoia: ['#7d6332', '#a87e37', '#c5953f', '#d8a84c'],
      understory: ['#4f5a36', '#7a7740', '#9a8c46', '#ad9b4e',
                   '#8a5f2f', '#c07c30', '#dd8a38', '#e8a052',
                   '#8a4f35', '#b86536', '#cc7238', '#d78a50'],
    },
    winter: {
      background: '#cfcbbd',
      groundTint: [1.30, 1.12, 0.95],
      bamboo_leaf: '#6d8755',
      pine: ['#1f3b2b', '#3a5431', '#506b3b', '#667f45'],
      ginkgo: ['#7d6f4a', '#968457', '#a99a68', '#b8ac7c'],
      metasequoia: ['#645e45', '#777455', '#868765', '#979b74'],
      understory: ['#4a4d3c', '#6a6a4e', '#7f7f5e', '#8e8e6c',
                   '#6f664a', '#94835a', '#a89567', '#b7a574',
                   '#6d4f42', '#84604e', '#96705a', '#a58066'],
    },
  };
  // 葉子材質名 → 調色盤分組。松竹冬季仍留青，銀杏/水杉/林下闊葉冬季枯褐。
  const LEAF_GROUPS = {
    M_bamboo_leaf: 'bamboo_leaf',
    M_pine: 'pine',
    M_ginkgo: 'ginkgo',
    M_metasequoia: 'metasequoia',
    M_bodhi: 'ginkgo',
    M_understory: 'understory',
  };
  // 小菩提樹葉片四季色（#22）：取自 offline 版 .heart-leaf 的四季 fill，保持視覺一致
  const BODHI_LEAF_COLORS = {
    spring: 0x8bab56, summer: 0x638e48, autumn: 0xdaaa59, winter: 0xd0b877,
  };
  let bodhiLeafMaterials = null;   // 小菩提樹葉片材質陣列，applySeason 換季時同步變色
  const seasonParam = new URLSearchParams(location.search).get('season');
  const SEASON_KEYS = ['spring', 'summer', 'autumn', 'winter'];
  function monthSeason(month /* 0-11 */) {
    return month >= 2 && month <= 4 ? 'spring'
      : month >= 5 && month <= 7 ? 'summer'
      : month >= 8 && month <= 10 ? 'autumn' : 'winter';
  }
  let currentSeason = SEASON_KEYS.includes(seasonParam)
    ? seasonParam
    : monthSeason(new Date().getMonth());
  // 收集葉子材質與其原始色（同一材質可能被多個 mesh 共用）
  const originalLeafColors = new Map();   // material.uuid -> original hex
  const leafMaterials = new Map();        // material.uuid -> { material, group, index }
  temple.traverse(obj => {
    if (!obj.isMesh) return;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const m of mats) {
      if (!m || !m.name || originalLeafColors.has(m.uuid)) continue;
      let group = null, index = -1;
      for (const prefix of Object.keys(LEAF_GROUPS)) {
        if (m.name === prefix) { group = LEAF_GROUPS[prefix]; index = 0; break; }
        const mIdx = m.name.match(new RegExp('^' + prefix + '_(\\d+)$'));
        if (mIdx) { group = LEAF_GROUPS[prefix]; index = Number(mIdx[1]); break; }
      }
      if (!group) continue;
      originalLeafColors.set(m.uuid, m.color.getHex());
      leafMaterials.set(m.uuid, { material: m, group, index });
    }
  });
  // 地面頂點色（terrain 的 COLOR_0）：M_ground 由 ShaderNodeVertexColor 驅動，
  // 改 material.color 無效，須直接改 geometry.attributes.color。保存原始色供每季重算。
  let groundColorAttr = null;
  let originalGroundColors = null;
  let seasonalGroundStrength = null;
  {
    const terrainMesh = temple.getObjectByName('terrain');
    if (terrainMesh?.isMesh && terrainMesh.geometry?.attributes?.color) {
      groundColorAttr = terrainMesh.geometry.attributes.color;
      originalGroundColors = groundColorAttr.array.slice();   // Float32Array 副本
      seasonalGroundStrength = new Float32Array(groundColorAttr.count);
      const vertex = new THREE.Vector3();
      const positions = terrainMesh.geometry.attributes.position;
      for (let index = 0; index < seasonalGroundStrength.length; index++) {
        vertex.fromBufferAttribute(positions,index).applyMatrix4(terrainMesh.matrixWorld);
        // 後山用較淡的青綠襯托近景，保留少量季節色。
        seasonalGroundStrength[index] = 1 - .88 * THREE.MathUtils.smoothstep(-vertex.z,25,40);
      }
    }
  }
  function applySeason(season) {
    const palette = SEASON_PALETTES[season];
    pondDetails.setSeason(season);
    const litter = temple.getObjectByName('court_autumn_leaves');
    if (litter) litter.visible = season === 'autumn';
    scene.background.set(palette.background);
    for (const { material, group, index } of leafMaterials.values()) {
      const target = palette[group][index] ?? palette[group][0];
      material.color.set(target);
      material.needsUpdate = true;
    }
    // 地面頂點色隨季節乘 tint（保留草地紋理明暗，只偏移色相）
    if (groundColorAttr && originalGroundColors) {
      const [tr, tg, tb] = palette.groundTint;
      const src = originalGroundColors;
      const dst = groundColorAttr.array;
      for (let i = 0; i < dst.length; i += 3) {
        const strength = seasonalGroundStrength[i / 3];
        dst[i]     = Math.min(1, src[i]     * THREE.MathUtils.lerp(1,tr,strength));
        dst[i + 1] = Math.min(1, src[i + 1] * THREE.MathUtils.lerp(1,tg,strength));
        dst[i + 2] = Math.min(1, src[i + 2] * THREE.MathUtils.lerp(1,tb,strength));
      }
      groundColorAttr.needsUpdate = true;
    }
    // 小菩提樹葉片換季變色（#22）：葉色取自 offline 版 .heart-leaf 四季色，保持視覺一致
    if (bodhiLeafMaterials?.length) {
      const leafColor = BODHI_LEAF_COLORS[season];
      for (const m of bodhiLeafMaterials) {
        m.color.set(leafColor);
        m.needsUpdate = true;
      }
    }
  }
  applySeason(currentSeason);
  const weather = createTempleWeather(scene,temple,groundColorAttr,{ dampCourts: currentSeason === 'autumn' });
  const weatherControl = document.getElementById('weather');
  weatherControl.value = currentSeason === 'winter' ? 'snow' : 'sunny';
  weather.setWeather(weatherControl.value);
  weatherControl.onchange = () => weather.setWeather(weatherControl.value);
  weatherControl.disabled = false;

  const local = new THREE.Vector3();
  temple.traverse(obj => {
    if (!obj.isMesh || !/^(gate_(roof|pier|col|eave_plate|stone_skirt|architrave)|forecourt_rock_|fenggan_(rail|post)|pond_(long|end|post_caps|water)|rear_gallery_|library_|memorial_|bell_|temple_bell|bodhi_cushion|ancient_bodhi)/.test(obj.name)) return;
    if (obj.name === 'pond_water') {
      obj.receiveShadow = true;
      return;
    }
    obj.castShadow = true;
    obj.receiveShadow = true;
  });
  const worldCenter = obj => obj.getWorldPosition(new THREE.Vector3());
  const segment = prefix => {
    const entries = [];
    temple.traverse(obj => {
      if (obj.isMesh && new RegExp('^'+prefix+'_(\\d+)$').test(obj.name)) entries.push(obj);
    });
    return entries.sort((a,b) => Number(a.name.split('_').at(-1)) - Number(b.name.split('_').at(-1)));
  };
  const [bridge, outer, inner, pond, hall] = [
    'fenggan_deck', 'approach_outer', 'approach_inner', 'pond_side_path', 'main_hall_approach'
  ].map(segment);
  const gate = temple.getObjectByName('gate_base');
  const mainBase = temple.getObjectByName('main_hall_base');
  const terrain = temple.getObjectByName('terrain');
  const censer = temple.getObjectByName('main_hall_censer');
  const ash = temple.getObjectByName('censer_ash');
  const ancientBodhi = temple.getObjectByName('ancient_bodhi');
  const bodhiCushion = temple.getObjectByName('bodhi_cushion');
  const memorialTable = temple.getObjectByName('memorial_table');
  const terraces = [];
  temple.traverse(obj => {
    if (obj.isMesh && obj.name.startsWith('temple_terrace_') && !/_(flags|retaining_courses)$/.test(obj.name)) {
      terraces.push(obj);
    }
  });
  const casting = [...bridge, ...outer, gate, ...inner, ...pond, ...hall,
    ...terraces, ...segment('main_hall_court'), mainBase];
  if (!terrain || casting.some(obj => !obj) || [bridge,outer,inner,pond,hall].some(list => !list.length)) {
    throw new Error('全寺模型缺少石徑、橋面或臺階');
  }
  casting.push(...['rear_terrace_steps', 'meditation_hall_steps', 'memorial_hall_steps'].flatMap(segment));
  casting.push(...['visitor_path_bell', 'visitor_path_rear', 'visitor_path_library'].flatMap(segment));
  for (const name of ['meditation_hall_base', 'memorial_hall_base']) {
    const base = temple.getObjectByName(name);
    if (base) casting.push(base);
  }
  const floors = casting.map(obj => {
    obj.receiveShadow = true;
    return { obj, bounds: new THREE.Box3().setFromObject(obj) };
  });
  terrain.receiveShadow = true;
  const ray = new THREE.Raycaster();
  ray.ray.direction.set(0, -1, 0);
  function heightAt(x, z) {
    ray.ray.origin.set(x, 40, z);
    const candidates = floors.filter(({bounds: b}) => x >= b.min.x && x <= b.max.x && z >= b.min.z && z <= b.max.z);
    return ray.intersectObjects(candidates.map(({obj}) => obj), false)[0]?.point.y
      ?? ray.intersectObject(terrain, false)[0]?.point.y
      ?? 0;
  }
  // ============================================================
  // 小菩提樹（#22）：程序化生成一株 3D 小菩提樹，隨本機行持紀錄成長。
  // 行持紀錄沿用 offline 版 key「qixin-temple-offline-v1」的 actions 結構，
  // 兩版共享同一份紀錄，樹形一致、更新後不重複增長（project-plan 要求）。
  // 成長：0 筆=樹苗；1 筆=長高+新芽；之後每筆添一葉，逐步成主枝/側枝/樹冠，
  // 前幾次變化明顯、之後趨緩，葉量封頂 90（對齊 offline 版）。換季只變葉色、成長保留。
  // ============================================================
  const BODHI_STORE = 'qixin-temple-offline-v1';
  const BODHI_MAX_LEAVES = 90;
  // ============================================================
  // 行持記錄層（#23）：沿用 offline 版 key「qixin-temple-offline-v1」的
  // {version:1, avatar, actions, lamps, sound} 結構，兩版共享同一份紀錄。
  // 每次有效完成行持 push 一筆 {id, kind, time, ...detail}，小菩提樹隨之成長。
  // kind 對齊 offline 版：incense(上香)/join(合十)/bow(跪拜)/meditation(靜坐)/
  // wish(許願)/bell(撞鐘)/reading(讀經)/lamp(留燈)。
  // ============================================================
  let recordState = null;
  function readRecord() {
    if (recordState) return recordState;
    try {
      const stored = localStorage.getItem(BODHI_STORE);
      if (stored) {
        const parsed = JSON.parse(stored);
        if (parsed?.version === 1 && Array.isArray(parsed.actions) && Array.isArray(parsed.lamps)) {
          recordState = parsed;
        }
      }
    } catch { /* 忽略解析失敗，按空記錄處理 */ }
    if (!recordState) recordState = { version: 1, avatar: null, actions: [], lamps: [], sound: true };
    return recordState;
  }
  // 寫入一筆行持，成功返回 true；同時寫回 storage 並觸發小菩提樹重建。
  function appendAction(kind, detail = {}) {
    const current = readRecord();
    const time = Date.now();
    const id = (globalThis.crypto?.randomUUID?.() || time + '-' + Math.random().toString(36).slice(2));
    return saveRecord({ ...current, actions: [...current.actions, { id, kind, time, ...detail }] });
  }
  // 一次提交所有燈及對應行持。局部寫入會讓重試時重複留燈。
  function appendLamps(notes) {
    const current = readRecord();
    const time = Date.now();
    const lamps = notes.map((note, index) => ({
      id: globalThis.crypto?.randomUUID?.() || `${time}-${Math.random().toString(36).slice(2)}-${index}`,
      time, note,
    }));
    return saveRecord({
      ...current,
      actions: [...current.actions, ...lamps.map(({ id, time }) => ({ id, time, kind: 'lamp' }))],
      lamps: [...current.lamps, ...lamps],
    });
  }

  function saveRecord(next) {
    try {
      localStorage.setItem(BODHI_STORE, JSON.stringify(next));
    } catch {
      return false;
    }
    const previous = recordState;
    recordState = next;
    if (previous.actions.length !== next.actions.length) rebuildBodhi(next.actions.length);
    if (previous.lamps !== next.lamps) showMemorialLamps(next.lamps.length);
    return true;
  }
  const bodhiGroup = new THREE.Group();
  bodhiGroup.name = '小菩提樹';
  scene.add(bodhiGroup);
  const oldTree = ancientBodhi ? worldCenter(ancientBodhi) : new THREE.Vector3(9, 0, 6.1);
  const bodhiX = oldTree.x + 2.5, bodhiZ = oldTree.z - .1;
  bodhiGroup.position.set(bodhiX, heightAt(bodhiX, bodhiZ), bodhiZ);
  const meditationStage = oldTree.clone().add(new THREE.Vector3(-.5,0,1.55));
  meditationStage.y = heightAt(meditationStage.x,meditationStage.z);

  const bodhiTrunkMaterial = new THREE.MeshStandardMaterial({ color: 0x6b4a33, roughness: .85 });
  const bodhiLeafMaterial = new THREE.MeshStandardMaterial({ color: BODHI_LEAF_COLORS[currentSeason], roughness: .75 });
  bodhiLeafMaterials = [bodhiLeafMaterial];

  const bodhiTrunk = new THREE.Mesh(new THREE.CylinderGeometry(.06, .10, 1, 8), bodhiTrunkMaterial);
  bodhiTrunk.castShadow = bodhiTrunk.receiveShadow = true;
  bodhiTrunk.position.y = .5;
  bodhiGroup.add(bodhiTrunk);

  const bodhiLeafGeometry = new THREE.SphereGeometry(.14, 6, 5);
  const bodhiLeaves = [];   // 每片葉子的 mesh 引用
  const bodhiBranches = []; // 分枝網格

  function readBodhiCount() {
    const record = readRecord();
    return record ? record.actions.length : 0;
  }

  function rebuildBodhi(count) {
    const capped = Math.min(count, BODHI_MAX_LEAVES);
    for (const leaf of bodhiLeaves) leaf.parent?.remove(leaf);
    for (const branch of bodhiBranches) branch.parent?.remove(branch);
    bodhiLeaves.length = 0;
    bodhiBranches.length = 0;

    // 主幹隨葉數緩慢加高、加粗：0 筆樹苗、1 筆長高新芽、之後逐片添葉
    const height = .55 + Math.min(capped, 24) * .12;
    const trunkScale = .7 + Math.min(capped, 24) * .035;
    bodhiTrunk.scale.set(trunkScale, height, trunkScale);
    bodhiTrunk.position.y = height / 2;

    // 分枝：葉數越多分枝越多（主枝→側枝），固定方向繞主幹向外、向上擴展樹冠
    const branchCount = capped >= 2 ? Math.min(Math.floor((capped - 1) / 4) + 1, 5) : 0;
    for (let b = 0; b < branchCount; b++) {
      const ang = (b / branchCount) * Math.PI * 2 + .6;
      const branchY = height * (.45 + (b % 3) * .18);
      const branchLen = .45 + Math.min(capped, 24) * .05;
      const branch = new THREE.Mesh(
        new THREE.CylinderGeometry(.025, .05, branchLen, 6), bodhiTrunkMaterial);
      branch.position.set(Math.sin(ang) * trunkScale * .25, branchY, Math.cos(ang) * trunkScale * .25);
      branch.rotation.z = Math.cos(ang) * .9;
      branch.rotation.x = -Math.sin(ang) * .9;
      branch.castShadow = true;
      bodhiGroup.add(branch);
      bodhiBranches.push(branch);
    }

    // 葉片：樹苗即有 2 片基礎嫩葉，之後每筆添一葉（含 1 筆時的新芽），封頂 90
    const leafTotal = Math.min(2 + capped, BODHI_MAX_LEAVES);
    for (let i = 0; i < leafTotal; i++) {
      const t = leafTotal <= 1 ? 0 : i / (leafTotal - 1);
      const phi = t * Math.PI * .82;
      const theta = i * 2.39996;   // 黃金角，均勻分佈
      const radius = .28 + Math.min(t * 1.5, 1.1) * (1 + Math.min(capped, 24) * .03);
      const leaf = new THREE.Mesh(bodhiLeafGeometry, bodhiLeafMaterial);
      leaf.position.set(
        Math.sin(phi) * Math.cos(theta) * radius,
        height + .08 + Math.cos(phi) * radius * .8,
        Math.sin(phi) * Math.sin(theta) * radius,
      );
      leaf.castShadow = true;
      bodhiGroup.add(leaf);
      bodhiLeaves.push(leaf);
    }
  }

  const memorialLamps = [];
  if (memorialTable) {
    const wax = new THREE.MeshStandardMaterial({ color: 0xc69056, roughness: .8 });
    const flame = new THREE.MeshBasicMaterial({ color: 0xffbc58 });
    const vesselShape = new THREE.CylinderGeometry(.11,.075,.075,18);
    const flameShape = new THREE.SphereGeometry(.031,10,8);
    for (let index = 0; index < 6; index++) {
      const lamp = new THREE.Group();
      lamp.add(new THREE.Mesh(vesselShape,wax));
      const wick = new THREE.Mesh(flameShape,flame);
      wick.position.y = .095;
      wick.scale.y = 1.7;
      lamp.add(wick);
      lamp.position.set((index-2.5)*.45,.095,0);
      memorialTable.add(lamp);
      memorialLamps.push(lamp);
    }
  }
  function showMemorialLamps(count) {
    memorialLamps.forEach((lamp,index) => { lamp.visible = index < count; });
  }
  rebuildBodhi(readBodhiCount());
  showMemorialLamps(readRecord().lamps.length);
  window.addEventListener('storage', event => {
    if (event.key === BODHI_STORE || event.key === null) {
      recordState = null;   // 讓下次 readRecord() 重新讀取 storage，避免記憶體快取過期
      rebuildBodhi(readBodhiCount());
      showMemorialLamps(readRecord().lamps.length);
    }
  });

  const pondCenters = pond.map(worldCenter);
  const closestStation = point => {
    let nearest = 0;
    for (let i = 1; i < pondCenters.length; i++) {
      if (pondCenters[i].distanceToSquared(point) < pondCenters[nearest].distanceToSquared(point)) nearest = i;
    }
    return nearest;
  };
  const startPond = closestStation(worldCenter(inner.at(-1)));
  const endPond = closestStation(worldCenter(hall[0]));
  const route = [
    ...bridge.map(worldCenter), ...outer.map(worldCenter), worldCenter(gate),
    ...inner.map(worldCenter), ...pondCenters.slice(startPond, endPond + 1), ...hall.map(worldCenter)
  ];
  // Adjacent tread centres describe the real path. Keep only direction changes
  // so short treads do not artificially slow the existing distance-based gait.
  const waypoints = route.filter((point, index) => {
    if (index === 0 || index === route.length - 1) return true;
    const before = route[index-1], after = route[index+1];
    const ax = point.x-before.x, az = point.z-before.z;
    const bx = after.x-point.x, bz = after.z-point.z;
    return Math.abs(Math.atan2(ax*bz-az*bx, ax*bx+az*bz)) > .08;
  });

  const root = new THREE.Group();
  const elderAtTemple = new THREE.Group();
  scene.add(root, elderAtTemple);
  elderAtTemple.visible = false;
  const encounterParameter = new URLSearchParams(location.search).get('encounter');
  const reviewEncounter = encounterParameter === 'none' || !!findEncounter(encounterParameter);
  let encounterRequest = 0;
  let visibleEncounter = null;

  function hideEncounter() {
    encounterRequest++;
    visibleEncounter = null;
    elderAtTemple.visible = false;
    meetElder.hidden = true;
  }
  function fitOverview() {
    controls.target.set(4, 5, 5);
    if (camera.aspect < .85) camera.position.set(115, 125, 160);
    else camera.position.set(62, 73, 93);
    controls.update();
  }

  let gait, following = false, phase = 'ready', resetFollow = true;
  let firstPerson = true;
  let guidedDestination = null;
  let lastStop = 'gate';
  let view = 'overview';
  const localRitual = createLayRitual(temple.getObjectByName('main_hall_shrine'),bodhiCushion);
  localRitual.stage.visible = false;
  scene.add(localRitual.stage);
  const ritualModels = new Map();
  const ritualButtons = ['palms', 'kneel', 'sit'].map(id => document.getElementById(id));
  let ritualRequest = 0;
  let ritualPose;
  // 本次進入行持視圖已完成的姿勢（防連點重複計數，對齊 offline 版 waitForRitual 防連點）
  const ritualDone = new Set();
  // 盤坐計時（#23）：坐下不立即記帳，計時走完才記一筆（對齊 offline 版 meditation 邏輯）。
  let meditation = null;   // { minutes, until } | null
  let meditationRequest = 0;   // 使計時與離開行持視圖/切姿勢後失效
  let meditationToSave = null;

  function leaveRitual() {
    ritualRequest++;
    ritualPose = undefined;
    ritualDone.clear();
    meditation = null;
    meditationToSave = null;
    meditationRequest++;
    sitTimer.hidden = sitMinutes.hidden = sitStart.hidden = sitCancel.hidden = sitSave.hidden = true;
    localRitual.stage.visible = false;
    if (bodhiCushion) bodhiCushion.visible = true;
    temple.visible = true;
    scene.background.set(SEASON_PALETTES[currentSeason].background);
    document.body.classList.remove('ritual-view');
    mat.hidden = kneelConfirm.hidden = ritualAngle.hidden = true;
    ritualButtons.forEach(button => { button.disabled = false; });
  }
  const frameOffset = new THREE.Vector3();
  const alternate = new THREE.Vector3();
  const feet = new THREE.Vector3();
  const lastCameraCheck = new THREE.Vector3(Infinity, 0, 0);
  const cameraRay = new THREE.Raycaster();
  const obstacles = [];
  temple.traverse(obj => {
    if (obj.isMesh && /^(ancient_|woodland_|approach_wall_|fenggan_(rail|post)|pond_(long|end)_(rail|post)|gate_leaf_board_|hall_lantern_|.*_(wall|pier|roof|col\d))/.test(obj.name)) {
      obstacles.push({ obj, bounds: new THREE.Box3().setFromObject(obj) });
    }
  });
  let shoulder = -1, cameraDistance = 4.85, lastHeading = 0;
  function cameraClearance(target, destination) {
    cameraRay.ray.origin.copy(target);
    cameraRay.ray.direction.subVectors(destination, target).normalize();
    cameraRay.far = destination.distanceTo(target);
    const nearby = obstacles.filter(({bounds}) => cameraRay.ray.intersectsBox(bounds));
    const hits = cameraRay.intersectObjects(nearby.map(({obj}) => obj), false);
    return hits.length ? hits[0].distance : cameraRay.far;
  }
  function usableCameraDistance(destination) {
    feet.copy(local);
    feet.y -= .86;
    const distance = local.distanceTo(destination);
    const lowerSightline = cameraClearance(feet, destination) * distance / feet.distanceTo(destination);
    return Math.min(cameraClearance(local, destination), lowerSightline);
  }
  function shoulderView(out, yaw, side) {
    return out.set(Math.sin(yaw+side*1.09)*4.4, 2.02, Math.cos(yaw+side*1.09)*4.4).add(local);
  }
  const sunOffset = new THREE.Vector3(-8, 17, 10);
  function aimLocalLight(position) {
    sun.target.position.copy(position);
    sun.position.copy(position).add(sunOffset);
  }
  function follow(delta) {
    const yaw = root.rotation.y;
    if (firstPerson) {
      // Stay over the walker's footprint so columns and walls beside the path
      // cannot slide between the lens and the route.
      const moving = phase === 'walking' && gait.step?.lead;
      const stepLift = moving ? .018 * Math.sin(Math.PI * gait.step.elapsed / gait.step.duration) ** 2 : 0;
      const eye = root.position.y + roles[currentRole].height - .15 + stepLift;
      const easedEye = THREE.MathUtils.lerp(camera.position.y,eye,1-Math.exp(-12*delta));
      camera.position.set(root.position.x,
        resetFollow ? eye : THREE.MathUtils.clamp(easedEye,eye-.12,eye+.12),root.position.z);
      controls.target.copy(camera.position).add(frameOffset.set(6*Math.sin(yaw),-.36,6*Math.cos(yaw)));
      camera.lookAt(controls.target);
      aimLocalLight(root.position);
      resetFollow = false;
      return;
    }
    local.set(root.position.x, root.position.y + 1.08, root.position.z);
    if (resetFollow || local.distanceToSquared(lastCameraCheck) > .3**2 || Math.abs(yaw-lastHeading) > .23) {
      shoulderView(frameOffset, yaw, shoulder);
      cameraDistance = usableCameraDistance(frameOffset);
      if (cameraDistance < 4.15) {
        const oppositeClearance = usableCameraDistance(shoulderView(alternate, yaw, -shoulder));
        if (oppositeClearance > cameraDistance+.55) {
          shoulder *= -1;
          cameraDistance = oppositeClearance;
        }
      }
      lastCameraCheck.copy(local);
      lastHeading = yaw;
    }
    shoulderView(frameOffset, yaw, shoulder);
    frameOffset.sub(local).setLength(Math.max(.28, cameraDistance-.26)).add(local);
    const blend = resetFollow || camera.position.distanceTo(local) > cameraDistance
      ? 1 : 1 - Math.exp(-4 * delta);
    camera.position.lerp(frameOffset, blend);
    controls.target.lerp(local, blend);
    aimLocalLight(root.position);
    resetFollow = false;
  }

  walkCamera.onclick = () => {
    if (view !== 'walk') return;
    firstPerson = !firstPerson;
    walkCamera.setAttribute('aria-pressed',String(firstPerson));
    controls.enabled = !firstPerson && !following;
    resetFollow = true;
    follow(0);
  };

  let frameIncense;
  const applySize = () => {
    camera.aspect = canvas.clientWidth / canvas.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(canvas.clientWidth, canvas.clientHeight, false);
    if (view === 'overview') fitOverview();
    if (view === 'meeting') focusEncounter();
    if (view === 'incense') frameIncense?.();
  };
  window.addEventListener('resize', applySize);
  applySize();
  overview.onclick = () => {
    if (view !== 'overview') void enterOverview(reviewEncounter ? findEncounter(encounter.value) : rollEncounter());
  };
  forecourt.disabled = false;
  forecourt.onclick = () => {
    leaveRitual();
    hideEncounter();
    resetWalking();
    lastStop = 'gate';
    root.visible = false;
    view = 'forecourt';
    controls.enabled = true;
    controls.target.set(25,2.3,31.4);
    if (camera.aspect < .85) camera.position.set(49,16,32.5);
    else camera.position.set(42,12.5,32.2);
    aimLocalLight(controls.target);
    sun.castShadow = true;
    sun.shadow.autoUpdate = false;
    sun.shadow.needsUpdate = true;
    controls.update();
  };
  if (censer && ash) {
    const ashes = new THREE.Box3().setFromObject(ash);
    const sticks = new THREE.Group();
    sticks.name = '三炷香';
    const height = .64;
    const shaft = new THREE.CylinderGeometry(.013,.014,height,10);
    const tip = new THREE.SphereGeometry(.021,8,6);
    const incenseColor = new THREE.MeshStandardMaterial({color:0x8e3f2d,roughness:.81});
    const emberColor = new THREE.MeshBasicMaterial({color:0xdb5a2f});
    const ashTop = ashes.getCenter(new THREE.Vector3());
    ashTop.y = ashes.max.y;
    const top = censer.worldToLocal(ashTop).y;
    for (const index of [-1,0,1]) {
      const stick = new THREE.Group();
      stick.position.set(index*.116,top-.011,0);
      stick.rotation.z = -index*.10;
      const stem = new THREE.Mesh(shaft,incenseColor);
      const ember = new THREE.Mesh(tip,emberColor);
      stem.position.y = height/2;
      ember.position.y = height;
      stick.add(stem,ember);
      sticks.add(stick);
    }
    const center = censer.getWorldPosition(new THREE.Vector3());
    frameIncense = () => {
      const pullback = Math.max(1,.6/camera.aspect);
      controls.target.copy(center).y += .72;
      camera.position.copy(center).add(new THREE.Vector3(2.85*pullback,1.93,-.72*pullback));
      controls.update();
    };
    const selection = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const down = new THREE.Vector2();
    function lightIncense() {
      if (guidedDestination) return;
      leaveRitual();
      hideEncounter();
      resetWalking();
      root.visible = false;
      if (sticks.parent === null) {
        // 上香完成記一筆（#23）：成功保存後才掛香，失敗提示並允許原地重試（#22/#23）。
        if (appendAction('incense')) {
          censer.add(sticks);
          incense.textContent = '已點三炷香';
          incense.setAttribute('aria-pressed','true');
          status.hidden = false;
          status.textContent = '上香圓滿，小菩提樹添了一片葉。';
        } else {
          status.hidden = false;
          status.textContent = '紀錄未能儲存，請再點一次香。';
        }
      }
      following = false;
      view = 'incense';
      aimLocalLight(center);
      sun.shadow.autoUpdate = false;
      sun.shadow.needsUpdate = true;
      controls.enabled = true;
      frameIncense();
    }
    incense.disabled = false;
    incense.onclick = lightIncense;
    canvas.addEventListener('pointerdown', event => down.set(event.clientX,event.clientY));
    canvas.addEventListener('pointerup', event => {
      if (view === 'ritual') return;
      if (!event.isPrimary || Math.hypot(event.clientX-down.x,event.clientY-down.y)>7) return;
      const bounds = canvas.getBoundingClientRect();
      pointer.set(2*(event.clientX-bounds.left)/bounds.width-1,1-2*(event.clientY-bounds.top)/bounds.height);
      selection.setFromCamera(pointer,camera);
      if (selection.intersectObject(censer,true).length) lightIncense();
    });
  }
  status.hidden = true;

  let time = performance.now();
  renderer.setAnimationLoop(now => {
    const delta = Math.min(.05, (now-time)/1000);
    time = now;
    if (currentModel?.parent === root) gait?.update(delta);
    if (phase === 'pausing' && !gait.busy) {
      phase = 'paused';
      following = false;
      controls.enabled = !firstPerson;
      walk.textContent = '繼續步行';
      walk.disabled = false;
      if (!guidedDestination) {
        walker.disabled = false;
        ritualButtons.forEach(button => { button.disabled = false; });
      }
    }
    if (phase === 'walking' && !gait.busy) {
      finishWalking();
    }
    const throughEyes = view === 'walk' && firstPerson;
    const lens = throughEyes ? (camera.aspect < .75 ? 66 : 50) : 43;
    if (camera.fov !== lens) {
      camera.fov = lens;
      camera.updateProjectionMatrix();
    }
    if (view === 'walk' && (following || throughEyes)) follow(delta);
    if (meditation) updateMeditationTimer();
    if (!throughEyes) controls.update();
    weather.update(delta,controls.target);
    pondDetails.update(delta,camera.position);
    updateAvatarLabel();
    roomFill.visible = view === 'destination' && roomLit;
    const showWalker = root.visible;
    if (throughEyes) root.visible = false;
    renderer.render(scene, camera);
    root.visible = showWalker;
  });

  const roles = {
    elder: { url: '../characters/elder/3d/elder.glb', height: 1.68 },
    man: { url: '../characters/laypeople/3d/man.glb', height: 1.68 },
    woman: { url: '../characters/laypeople/3d/woman.glb', height: 1.61 },
  };
  let currentRole, currentModel;
  let elderAsset, elderStance;
  const labelPosition = new THREE.Vector3();
  let ritualHeight = 0;

  function updateAvatarLabel() {
    const name = readRecord().avatarName;
    const figure = view === 'ritual' ? localRitual.figure : root.visible && root;
    avatarLabel.hidden = !name || !figure || !currentRole || currentRole === 'elder' ||
      (view === 'walk' && firstPerson);
    if (avatarLabel.hidden) return;
    labelPosition.set(0,(view === 'ritual' ? ritualHeight : roles[currentRole].height) + .09,0);
    camera.updateMatrixWorld();
    figure.localToWorld(labelPosition).project(camera);
    if (Math.abs(labelPosition.x) > 1 || Math.abs(labelPosition.y) > 1 || Math.abs(labelPosition.z) > 1) {
      avatarLabel.hidden = true;
      return;
    }
    if (avatarLabel.textContent !== name) avatarLabel.textContent = name;
    avatarLabel.style.left = `${(labelPosition.x + 1) * 50}%`;
    avatarLabel.style.top = `${(1 - labelPosition.y) * 50}%`;
  }

  const nameDialog = document.getElementById('avatar-name-dialog');
  const nameForm = nameDialog.querySelector('form');
  const nameFeedback = document.getElementById('avatar-name-feedback');
  const nameInput = nameForm.elements.avatarName;
  const nameSegments = typeof Intl.Segmenter === 'function' ? new Intl.Segmenter('zh-Hant') : null;
  editAvatarName.onclick = () => {
    nameInput.value = readRecord().avatarName || '';
    nameFeedback.hidden = true;
    nameDialog.showModal();
  };
  document.getElementById('close-avatar-name').onclick = () => nameDialog.close();
  nameForm.onsubmit = event => {
    event.preventDefault();
    const name = nameInput.value.trim().normalize('NFC');
    const length = [...(nameSegments ? nameSegments.segment(name) : name)].length;
    if (length > 8) {
      nameFeedback.hidden = false;
      nameFeedback.textContent = '名字最多 8 字，請縮短後再儲存。';
      return;
    }
    if (!saveRecord({ ...readRecord(), avatarName: name })) {
      nameFeedback.hidden = false;
      nameFeedback.textContent = '名字未能儲存，請再試一次。';
      return;
    }
    nameDialog.close();
  };

  async function prepareWalker(role) {
    const { url, height } = roles[role];
    const { scene: model } = await loadModel(url);
    const bounds = new THREE.Box3().setFromObject(model);
    model.scale.setScalar(height / (bounds.max.y - bounds.min.y));
    model.position.y = -bounds.min.y * model.scale.y;
    model.traverse(obj => { if (obj.isMesh) obj.castShadow = true; });
    return model;
  }

  function loadElder() {
    elderAsset ||= prepareWalker('elder').catch(error => {
      elderAsset = null;
      throw error;
    });
    return elderAsset;
  }

  async function enterOverview(point) {
    leaveRitual();
    hideEncounter();
    resetWalking();
    root.visible = false;
    view = 'overview';
    status.hidden = true;
    sun.castShadow = false;
    controls.enabled = true;
    fitOverview();
    if (!point) {
      if (reviewEncounter) {
        status.hidden = false;
        status.textContent = '相遇驗收：未遇見';
      }
      return;
    }
    const request = encounterRequest;
    try {
      const elder = await loadElder();
      if (request !== encounterRequest) return;
      elderAtTemple.position.set(point.x, heightAt(point.x, point.z), point.z);
      elderAtTemple.rotation.y = point.yaw;
      elderAtTemple.add(elder);
      if (!elderStance) {
        elderStance = new ElderGait(elderAtTemple, elder);
        elderStance.groundHeight = heightAt;
        elderStance.sampleFootGround = true;
      }
      elderStance.resetStance();
      visibleEncounter = point;
      elderAtTemple.visible = true;
      meetElder.hidden = false;
      meetElder.textContent = `老和尚在${point.name}`;
      aimLocalLight(elderAtTemple.position);
      sun.castShadow = true;
      sun.shadow.autoUpdate = false;
      sun.shadow.needsUpdate = true;
      if (reviewEncounter) focusEncounter();
    } catch (error) {
      if (request !== encounterRequest) return;
      status.hidden = false;
      status.textContent = '老和尚載入失敗，仍可繼續遊覽。';
      console.error(error);
    }
  }

  function focusEncounter() {
    if (!visibleEncounter) return;
    view = 'meeting';
    controls.enabled = true;
    local.copy(elderAtTemple.position).y += .88;
    const plaque = visibleEncounter.id === 1 && temple.getObjectByName('qixin_plaque_calligraphy');
    if (plaque) {
      controls.target.copy(worldCenter(plaque)).lerp(local, .45);
      controls.target.y -= .18;
      const horizontalDistance = Math.max(7,5.4 / camera.aspect);
      camera.position.copy(controls.target).add(new THREE.Vector3(horizontalDistance,.55,.32));
    } else {
      shoulderView(frameOffset, visibleEncounter.yaw, -1);
      shoulderView(alternate, visibleEncounter.yaw, 1);
      const left = usableCameraDistance(frameOffset), right = usableCameraDistance(alternate);
      const position = left >= right ? frameOffset : alternate;
      controls.target.copy(local);
      camera.position.copy(position).sub(local).setLength(Math.max(1.15, Math.max(left,right)-.26)).add(local);
    }
    aimLocalLight(elderAtTemple.position);
    sun.castShadow = true;
    sun.shadow.autoUpdate = false;
    sun.shadow.needsUpdate = true;
    controls.update();
    status.hidden = false;
    status.textContent = reviewEncounter
      ? `相遇點 ${visibleEncounter.id} · ${visibleEncounter.name}`
      : `老和尚在${visibleEncounter.name}停留。`;
  }

  meetElder.onclick = focusEncounter;
  const elderSelection = new THREE.Raycaster();
  const clickStart = new THREE.Vector2(), screenPoint = new THREE.Vector2();
  canvas.addEventListener('pointerdown', event => clickStart.set(event.clientX,event.clientY));
  canvas.addEventListener('pointerup', event => {
    if (!visibleEncounter || !event.isPrimary || Math.hypot(event.clientX-clickStart.x,event.clientY-clickStart.y) > 7) return;
    const bounds = canvas.getBoundingClientRect();
    screenPoint.set(2*(event.clientX-bounds.left)/bounds.width-1,1-2*(event.clientY-bounds.top)/bounds.height);
    elderSelection.setFromCamera(screenPoint,camera);
    const hit = elderSelection.intersectObject(elderAtTemple,true)[0];
    if (hit && cameraClearance(camera.position,hit.point) + .02 >= hit.distance) focusEncounter();
  });

  function placeAtStart(points = waypoints) {
    hideEncounter();
    if (currentModel.parent !== root) root.add(currentModel);
    root.position.copy(points[0]);
    root.position.y = heightAt(root.position.x, root.position.z);
    if (points.length > 1) {
      const direction = points[1].clone().sub(points[0]);
      root.rotation.y = Math.atan2(direction.x, direction.z);
    }
    gait.resetStance();
  }
  function showFollow() {
    leaveRitual();
    hideEncounter();
    root.visible = true;
    following = resetFollow = true;
    view = 'walk';
    walkCamera.hidden = false;
    controls.minDistance = .28;
    controls.enabled = false;
    sun.castShadow = true;
    sun.shadow.autoUpdate = true;
  }

  async function changeWalker(role, preview) {
    const model = await (role === 'elder' ? loadElder() : prepareWalker(role));
    root.add(model);
    let nextGait;
    try {
      nextGait = new ElderGait(root, model, role !== 'elder');
    } catch (error) {
      root.remove(model);
      throw error;
    }
    if (currentModel && currentModel !== model) root.remove(currentModel);
    currentModel = model;
    currentRole = role;
    ritualControls.hidden = role === 'elder';
    editAvatarName.hidden = role === 'elder';
    gait = nextGait;
    gait.groundHeight = heightAt;
    gait.sampleFootGround = true;
    phase = 'ready';
    walk.textContent = '從石橋步行';
    speed.textContent = '慢放 ½';
    speed.setAttribute('aria-pressed','false');
    root.visible = false;
    if (preview) {
      lastStop = 'gate';
      placeAtStart();
      showFollow();
    }
  }

  function aimRitual() {
    const side = ritualAngle.getAttribute('aria-pressed') === 'true';
    const portraitPalms = ritualPose === 'palms' && camera.aspect < .65;
    if (ritualPose === 'sit') {
      controls.target.copy(worldCenter(localRitual.figure)).y += .63;
      camera.position.copy(localRitual.stage.position).add(new THREE.Vector3(3.25,1.55,-.90));
    } else if (side) {
      const position = localRitual.figure.position;
      controls.target.set(position.x,portraitPalms ? .52 : .80,position.z+.05);
      camera.position.set(position.x+3.08,1.62,position.z-.45);
    } else {
      controls.target.set(0,portraitPalms ? .42 : 1.00,.53);
      camera.position.set(2.32,2.58,-5.8);
    }
    controls.update();
  }

  async function showRitual(pose, waiting = false, keepCamera = false) {
    if (currentRole === 'elder' || !gait || gait.busy || guidedDestination) return;
    if (pose === 'sit' && ritualPose === 'sit' && (meditation || meditationToSave)) return;
    hideEncounter();
    const request = ++ritualRequest;
    const suffix = waiting ? '' : '-' + pose;
    const url = '../characters/laypeople/3d/' + currentRole + suffix + '.glb';
    ritualButtons.forEach(button => { button.disabled = true; });
    try {
      if (!ritualModels.has(url)) {
        ritualModels.set(url, loadModel(url).then(gltf => gltf.scene).catch(error => {
          ritualModels.delete(url);
          throw error;
        }));
      }
      const model = await ritualModels.get(url);
      if (request !== ritualRequest) return;
      model.scale.copy(currentModel.scale);
      model.position.y = waiting ? currentModel.position.y : 0;
      following = root.visible = false;
      status.hidden = true;
      ritualPose = pose;
      view = 'ritual';
      walkCamera.hidden = true;
      controls.minDistance = 2;
      document.body.classList.add('ritual-view');
      const isSit = pose === 'sit' && !waiting;
      temple.visible = isSit;
      if (bodhiCushion) bodhiCushion.visible = !isSit;
      if (!isSit) scene.background.set('#ab8b67');
      else scene.background.set(SEASON_PALETTES[currentSeason].background);
      localRitual.stage.visible = true;
      localRitual.stage.position.set(0,0,0);
      if (isSit) localRitual.stage.position.copy(meditationStage);
      localRitual.place(pose, model, Number(mat.value), waiting);
      ritualHeight = new THREE.Box3().setFromObject(model).max.y - worldCenter(localRitual.figure).y;
      mat.hidden = pose !== 'kneel';
      kneelConfirm.hidden = !waiting;
      ritualAngle.hidden = pose === 'sit';
      // 盤坐(#23)：進入坐姿只顯示計時控件，計時走完才記一筆（對齊 offline 版）。
      sitMinutes.hidden = sitStart.hidden = !isSit;
      sitCancel.hidden = sitTimer.hidden = sitSave.hidden = true;
      meditation = meditationToSave = null;
      meditationRequest++;
      // 完成型姿勢寫入行持記錄（#23），防同一姿勢連點重複計入：
      // 合十=join、跪拜(跪上拜墊)=bow(帶拜墊)。盤坐由計時結束時另行記帳。
      if (!waiting && pose !== 'sit' && !ritualDone.has(pose)) {
        let kind = null, detail = {};
        if (pose === 'palms') kind = 'join';
        else if (pose === 'kneel') { kind = 'bow'; detail = { mat: Number(mat.value) + 1 }; }
        if (kind) {
          // 成功保存後才標記已完成；保存失敗提示並允許原地重試（#22/#23）。
          if (appendAction(kind, detail)) {
            ritualDone.add(pose);
            status.hidden = false;
            const name = pose === 'palms' ? '合十' : '跪拜';
            status.textContent = `${name}圓滿，小菩提樹添了一片葉。`;
          } else {
            status.hidden = false;
            status.textContent = '紀錄未能儲存，請再試一次。';
          }
        }
      }
      controls.enabled = true;
      if (!keepCamera) {
        ritualAngle.setAttribute('aria-pressed','false');
        ritualAngle.textContent = '看側面';
        aimRitual();
      }
      aimLocalLight(controls.target);
      sun.castShadow = true;
      sun.shadow.autoUpdate = false;
      sun.shadow.needsUpdate = true;
      controls.update();
    } catch (error) {
      if (request !== ritualRequest) return;
      status.hidden = false;
      status.textContent = '行持姿勢載入失敗，請再試一次。';
      console.error(error);
    } finally {
      if (request === ritualRequest) ritualButtons.forEach(button => { button.disabled = false; });
    }
  }

  ritualButtons.forEach(button => {
    button.onclick = () => showRitual(button.id, button.id === 'kneel');
  });
  mat.onchange = () => showRitual('kneel', true, true);
  kneelConfirm.onclick = () => showRitual('kneel', false, true);
  ritualAngle.onclick = () => {
    const sideways = ritualAngle.getAttribute('aria-pressed') !== 'true';
    ritualAngle.setAttribute('aria-pressed', String(sideways));
    ritualAngle.textContent = sideways ? '回正視角' : '看側面';
    aimRitual();
  };
  // 盤坐計時（#23）：開始打坐 → 倒數 → 歸零才記一筆；可中途結束（不記帳）。
  sitStart.onclick = () => {
    if (meditation || meditationToSave || ritualPose !== 'sit') return;
    const minutes = Number(sitMinutes.value) || 3;
    const request = ++meditationRequest;
    meditation = { minutes, until: Date.now() + minutes * 60000, request };
    status.hidden = true;
    sitMinutes.hidden = sitStart.hidden = true;
    sitCancel.hidden = sitTimer.hidden = false;
    updateMeditationTimer();
  };
  sitCancel.onclick = () => {
    meditation = null;
    meditationRequest++;
    sitTimer.hidden = true;
    sitMinutes.hidden = sitStart.hidden = false;
    sitCancel.hidden = true;
    status.hidden = false;
    status.textContent = '已結束打坐，未計入行持紀錄。';
  };
  function updateMeditationTimer() {
    if (!meditation || meditation.request !== meditationRequest || ritualPose !== 'sit') return;
    const remaining = Math.max(0, Math.ceil((meditation.until - Date.now()) / 1000));
    sitTimer.textContent = Math.floor(remaining / 60) + ':' + String(remaining % 60).padStart(2, '0');
    if (remaining > 0) return;
    // 計時走完：成功保存後才標記完成；失敗提示並允許重試（#22/#23）。
    meditationToSave = { minutes: meditation.minutes };
    meditation = null;
    sitTimer.hidden = sitCancel.hidden = true;
    saveMeditation();
  }
  function saveMeditation() {
    if (!meditationToSave) return;
    if (appendAction('meditation', meditationToSave)) {
      meditationToSave = null;
      sitSave.hidden = true;
      sitMinutes.hidden = sitStart.hidden = false;
      status.hidden = false;
      status.textContent = '靜坐圓滿，小菩提樹添了一片葉。';
    } else {
      status.hidden = false;
      sitSave.hidden = false;
      status.textContent = '紀錄未能儲存，可重試並保留已完成的打坐。';
    }
  }
  sitSave.onclick = saveMeditation;
  const matRay = new THREE.Raycaster();
  const matPointer = new THREE.Vector2();
  const matDown = new THREE.Vector2();
  canvas.addEventListener('pointerdown', event => matDown.set(event.clientX,event.clientY));
  canvas.addEventListener('pointerup', event => {
    if (ritualPose !== 'kneel' || !event.isPrimary ||
      Math.hypot(event.clientX-matDown.x,event.clientY-matDown.y) > 7) return;
    const rect = canvas.getBoundingClientRect();
    matPointer.set(2*(event.clientX-rect.left)/rect.width-1,1-2*(event.clientY-rect.top)/rect.height);
    matRay.setFromCamera(matPointer,camera);
    const hit = matRay.intersectObjects(localRitual.mats, false)[0];
    if (!hit) return;
    mat.value = String(localRitual.mats.indexOf(hit.object));
    mat.onchange();
  });

  const striker = temple.getObjectByName('bell_striker');
  const openVisit = setupTempleVisits({
    readRecord, appendAction, appendLamps,
    removeLamp(id) {
      const current = readRecord();
      return saveRecord({ ...current, lamps: current.lamps.filter(lamp => lamp.id !== id) });
    },
    setSound(sound) { return saveRecord({ ...readRecord(), sound }); },
    async strike(soundEnabled) {
      if (soundEnabled) playTempleBell();
      if (!striker) return;
      const start = striker.position.z;
      const began = performance.now();
      await new Promise(resolve => {
        function frame(now) {
          const progress = Math.min((now - began) / 420, 1);
          striker.position.z = start - .21 * Math.sin(Math.PI * progress);
          if (progress < 1) requestAnimationFrame(frame);
          else resolve();
        }
        requestAnimationFrame(frame);
      });
    },
    lightIncense() { incense.click(); },
    async performRitual(pose) {
      if (currentRole === 'elder') {
        try {
          await changeWalker('man', false);
          walker.value = 'man';
        } catch (error) {
          status.hidden = false;
          status.textContent = '居士載入失敗，請再試一次。';
          console.error(error);
          return;
        }
      }
      await showRitual(pose, pose === 'kneel');
    },
  });
  const destinations = {
    main: { name: '大雄寶殿', model: 'main_hall_base', camera: [.8,-.15,4.3] },
    pond: { name: '放生池', model: 'pond_water', camera: [5.35,1.52,3.8] },
    bell: { name: '鐘樓', model: 'temple_bell', camera: [2,.95,5] },
    meditation: { name: '禪堂', model: 'meditation_hall_base', camera: [8,4,8] },
    library: { name: '藏經閣', model: 'library_view_target', eye: 'library_view_eye' },
    memorial: { name: '追思堂', model: 'memorial_hall_view_target', eye: 'memorial_hall_view_eye' },
  };
  function resetWalking() {
    if (currentModel?.parent === root) gait.resetStance();
    following = false;
    phase = 'ready';
    walkCamera.hidden = true;
    controls.minDistance = 2;
    guidedDestination = null;
    skipWalk.hidden = true;
    if (!gait) return;
    walk.disabled = walker.disabled = destination.disabled = false;
    incense.disabled = !censer || !ash;
    walk.textContent = '從石橋步行';
    ritualButtons.forEach(button => { button.disabled = false; });
  }

  function beginWalking() {
    phase = 'walking';
    walk.textContent = '停留';
    walker.disabled = true;
    showFollow();
    destination.disabled = !!guidedDestination;
    incense.disabled = !!guidedDestination || !censer || !ash;
    skipWalk.hidden = !guidedDestination;
    ritualButtons.forEach(button => { button.disabled = true; });
  }

  function finishWalking() {
    if (guidedDestination) {
      arriveAt(guidedDestination);
      return;
    }
    lastStop = 'main';
    phase = 'done';
    walk.textContent = '重走石徑';
    walker.disabled = false;
    ritualButtons.forEach(button => { button.disabled = false; });
  }

  function arriveAt(key) {
    const place = destinations[key];
    leaveRitual();
    hideEncounter();
    resetWalking();
    lastStop = key;
    root.visible = false;
    status.hidden = true;
    view = 'destination';
    roomLit = !!place.eye;
    const landmark = temple.getObjectByName(place.model);
    if (landmark) {
      controls.target.copy(worldCenter(landmark));
      if (key === 'main') {
        // Frame the shrine from the gap between the court and the lower hall.
        controls.target.y += 1.95;
        controls.target.z += 2;
      }
      if (key === 'meditation') controls.target.lerp(oldTree, .5).y += .85;
      if (place.eye) {
        const eye = worldCenter(temple.getObjectByName(place.eye));
        const framing = Math.max(1,.72 / camera.aspect);
        camera.position.copy(eye).sub(controls.target).multiplyScalar(framing).add(controls.target);
        roomFill.position.copy(controls.target).lerp(eye, .38).y += .77;
      } else {
        camera.position.copy(controls.target).add(new THREE.Vector3(...place.camera));
      }
      controls.enabled = true;
      aimLocalLight(controls.target);
      sun.castShadow = true;
      sun.shadow.autoUpdate = true;
      controls.update();
    }
    openVisit(key, place.name);
  }

  destination.onchange = () => {
    const key = destination.value;
    destination.value = '';
    if (!destinations[key] || !gait) return;
    const plan = visitorRoutes.plan(lastStop,key);
    if (!plan || plan.length < 2) {
      arriveAt(key);
      return;
    }
    resetWalking();
    placeAtStart(plan);
    if (!gait.walk(plan)) {
      arriveAt(key);
      return;
    }
    guidedDestination = key;
    beginWalking();
    status.hidden = false;
    status.textContent = `步行前往${destinations[key].name}`;
  };
  skipWalk.onclick = () => { if (guidedDestination) arriveAt(guidedDestination); };

  try {
    const avatar = readRecord().avatar;
    const initialRole = avatar === 'man' || avatar === 'woman' ? avatar : 'elder';
    await changeWalker(initialRole, false);
    walker.value = initialRole;
    walk.disabled = speed.disabled = walker.disabled = destination.disabled = false;
    overview.disabled = false;
    if (reviewEncounter) {
      for (const point of encounterPoints) encounter.add(new Option(`${point.id} · ${point.name}`,point.id));
      encounter.value = encounterParameter;
      encounter.hidden = encounter.disabled = false;
      encounter.onchange = () => { void enterOverview(findEncounter(encounter.value)); };
    }
    if (view === 'overview') void enterOverview(reviewEncounter ? findEncounter(encounterParameter) : rollEncounter());
    walker.onchange = async () => {
      leaveRitual();
      hideEncounter();
      walk.disabled = speed.disabled = walker.disabled = destination.disabled = true;
      try {
        await changeWalker(walker.value, true);
        const saved = saveRecord({ ...readRecord(), avatar: currentRole === 'elder' ? 'none' : currentRole });
        status.hidden = saved;
        if (!saved) status.textContent = '形象未能儲存，請再試一次。';
      } catch (error) {
        walker.value = currentRole;
        status.hidden = false;
        status.textContent = '角色載入失敗，可繼續使用目前角色。';
        console.error(error);
      } finally {
        walk.disabled = speed.disabled = walker.disabled = destination.disabled = false;
      }
    };
    speed.onclick = () => {
      const slow = gait.rate === 1;
      gait.rate = slow ? .5 : 1;
      speed.textContent = slow ? '恢復原速' : '慢放 ½';
      speed.setAttribute('aria-pressed', String(slow));
    };
    walk.onclick = () => {
      if (phase === 'walking') {
        gait.halt();
        phase = 'pausing';
        walk.disabled = true;
        return;
      }
      if (phase === 'paused') {
        if (!gait.resume()) { finishWalking(); return; }
      } else {
        lastStop = 'gate';
        placeAtStart();
        if (!gait.walk(waypoints)) return;
      }
      beginWalking();
    };
  } catch (error) {
    status.hidden = false;
    status.textContent = '全寺可遊覽，老和尚載入失敗。';
    console.error(error);
  }
}

start().catch(error => {
  status.hidden = false;
  status.textContent = '全寺模型載入失敗，請從本機伺服器開啟專案。';
  console.error(error);
});
