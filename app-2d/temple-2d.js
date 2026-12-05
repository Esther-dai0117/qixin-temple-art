const naturalGait = {"man":[[97,10,172,417,92,89],[389,10,170,416,87,88],[704,11,167,406,85,82],[1017,10,170,415,84,91],[110,450,177,415,80,77],[401,450,180,415,80,81],[714,450,176,411,77,90],[1024,450,180,415,81,83]],"woman":[[101,10,148,415,80,83],[400,10,150,412,77,79],[726,10,147,413,74,63],[1056,10,154,413,74,70],[105,450,146,415,76,80],[407,450,148,413,71,72],[733,450,144,413,68,75],[1052,450,163,414,79,81]]};

const ritualTracks = {"man":[[104,3,107,327,49,56],[441,2,102,327,43,50],[747,50,146,280,112,68],[1102,3,101,326,46,51],[89,354,130,296,71,54],[414,363,136,287,70,53],[718,489,241,162,88,41],[1076,363,136,287,70,52]],"woman":[[107,9,137,431,62,68],[392,10,136,430,58,66],[697,66,191,374,151,94],[1055,10,134,430,56,64],[71,467,179,403,100,68],[370,488,186,380,78,79],[660,672,287,193,130,60],[1032,489,186,379,78,80]]};

const destinations = {
  main: '大雄寶殿', pond: '放生池', bell: '鐘樓', zen: '禪堂', library: '藏經閣', memorial: '追思堂',
};
const roles = { man: '男居士', woman: '女居士' };
const profileKey = 'qixin-temple-2d-visitor-v1';
const recordKey = 'qixin-temple-offline-v1';
const byId = id => document.getElementById(id);
const entrance = byId('entrance');
const corridor = byId('corridor');
const overview = byId('overview');
const visit = byId('visit');
const choose = byId('choose');
const guide = byId('guide');
const roleForm = byId('role-form');
const walkFigure = byId('walk-figure');
const ritualFigure = byId('ritual-figure');
const walkControls = document.querySelector('.walk-controls');
const mapWorld = document.querySelector('.map-world');
const gateForeground = mapWorld.querySelector('img').cloneNode();
gateForeground.alt = '';
gateForeground.className = 'gate-foreground';
gateForeground.hidden = true;
mapWorld.append(gateForeground);
const mapHits = [...overview.querySelectorAll('[data-destination]')];
const mats = [...document.querySelectorAll('[data-mat]')];
const segments = [[66.8,74.9],[67.2,72.5],[65.8,68.3],[64.9,65.4],[54.8,65.1],[50.9,62.9],[49.4,59.5],[52.8,56.9],[57.2,55.2],[55.4,52.6],[53.7,50.3],[52.2,47.7]]
  .slice(1).reduce((legs, end) => {
    const start = legs.at(-1)?.end ?? [66.8,74.9];
    const length = Math.hypot((end[0]-start[0])*11.22,(end[1]-start[1])*14.02);
    legs.push({start,end,length,offset: (legs.at(-1)?.offset ?? 0)+(legs.at(-1)?.length ?? 0)});
    return legs;
  }, []);
const routeLength = segments.at(-1).offset + segments.at(-1).length;
const gaitOrder = [1,0,2,3,5,4,6,7];
const emptyVisitor = { role: '', name: '' };
const idleRecord = () => ({ version: 1, avatar: null, actions: [], lamps: [], sound: true });
const nameCharacters = typeof Intl.Segmenter === 'function' ? new Intl.Segmenter('zh-Hant') : null;
let profile = emptyVisitor;
let activeVisitor = profile;
let walk;
let currentVisit = 'main';
let selectedMat = -1;
let ritualFrame = 0;
let ritualPending = '';
let ritualComplete = false;

function readLocal(key) {
  try { return JSON.parse(localStorage.getItem(key)); }
  catch { return null; }
}

function readRecord() {
  const record = readLocal(recordKey);
  return record?.version === 1 && Array.isArray(record.actions) && Array.isArray(record.lamps) ? record : idleRecord();
}

function shortName(value) {
  const name = value.trim().normalize('NFC');
  const units = nameCharacters ? [...nameCharacters.segment(name)].map(part => part.segment) : [...name];
  return units.slice(0,8).join('');
}

const storedProfile = readLocal(profileKey);
const oldRecord = readRecord();
if (Object.hasOwn(roles, storedProfile?.role)) {
  profile = { role: storedProfile.role, name: typeof storedProfile.name === 'string' ? shortName(storedProfile.name) : '' };
} else if (Object.hasOwn(roles, oldRecord.avatar)) {
  profile = { role: oldRecord.avatar, name: typeof oldRecord.avatarName === 'string' ? shortName(oldRecord.avatarName) : '' };
}

function showScene(scene, focus = scene) {
  for (const panel of [entrance,corridor,overview,visit]) panel.hidden = panel !== scene;
  focus.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

function chooseVisitor() {
  roleForm.elements.role.value = profile.role;
  byId('name').value = profile.name;
  choose.showModal();
}

function showMap() {
  if (guide.open) guide.close();
  stopWalking();
  byId('visitor').textContent = activeVisitor.role
    ? [activeVisitor.name,roles[activeVisitor.role]].filter(Boolean).join(' · ')
    : '自由遊覽';
  showScene(overview,byId('map-title'));
}

function enterAs(current, saved = true) {
  activeVisitor = current;
  choose.close();
  byId('storage-notice').hidden = saved;
  if (!visit.hidden) {
    resetRitual();
    updateVisit();
    if (!saved) byId('visit-status').textContent = '角色名稱暫時無法保存。';
  } else if (!overview.hidden) {
    showMap();
  } else {
    showScene(corridor);
  }
}

function sprite(canvas, image, pose, referenceHeight, size, mirror = false, anchor = 4) {
  const context = canvas.getContext('2d');
  context.clearRect(0,0,canvas.width,canvas.height);
  if (!image.complete || !image.naturalWidth) return;
  const [x,y,width,height] = pose;
  const scale = size/referenceHeight;
  context.save();
  context.translate(canvas.width/2,canvas.height);
  if (mirror) context.scale(-1,1);
  context.drawImage(image,x,y,width,height,-pose[anchor]*scale,-height*scale,width*scale,height*scale);
  context.restore();
}

function drawWalker(distance, paused = false) {
  const leg = segments.find(part => distance <= part.offset + part.length) ?? segments.at(-1);
  const t = (distance-leg.offset)/leg.length;
  const [x,y] = leg.start.map((value,index) => value+(leg.end[index]-value)*t);
  walkFigure.style.left = x+'%';
  walkFigure.style.top = y+'%';
  gateForeground.hidden = !activeVisitor.role || y > 73.2 || y < 64;
  mapWorld.style.transformOrigin = x+'% '+y+'%';
  mapWorld.style.transform = walk?.zoom ? 'scale(1.65)' : '';
  const role = activeVisitor.role;
  if (!role) return;
  const mirror = leg.end[0] < leg.start[0];
  if (paused) {
    const poses = ritualTracks[role];
    sprite(walkFigure,byId('ritual-'+role),poses[0],poses[0][3],70,mirror);
    return;
  }
  const atlas = naturalGait[role];
  const stride = Math.floor(distance/5.7)%8;
  const reverseStride = role === 'woman' && stride >= 4;
  const pose = atlas[gaitOrder[reverseStride ? stride-4 : stride]];
  sprite(walkFigure,byId('gait-'+role),pose,atlas[0][3],70,mirror !== reverseStride,5);
}

function stopWalking() {
  if (walk) cancelAnimationFrame(walk.frame);
  walk = undefined;
  walkControls.hidden = walkFigure.hidden = gateForeground.hidden = true;
  mapWorld.style.transform = '';
  for (const button of mapHits) button.disabled = false;
  byId('change-role').disabled = false;
  byId('pace').setAttribute('aria-pressed','false');
  byId('zoom').setAttribute('aria-pressed','false');
  byId('pause').textContent = '停留';
}

function tickWalk(now) {
  if (!walk || walk.paused) return;
  const elapsed = walk.last === null ? 0 : Math.min((now-walk.last)/1000,.05);
  walk.last = now;
  walk.distance = Math.min(routeLength,walk.distance+elapsed*(walk.slow ? 24 : 48));
  drawWalker(walk.distance);
  if (walk.distance === routeLength) {
    showVisit('main');
  } else {
    walk.frame = requestAnimationFrame(tickWalk);
  }
}

function startDestination(id) {
  if (id !== 'main') {
    showVisit(id);
    return;
  }
  showMap();
  for (const button of mapHits) button.disabled = true;
  byId('change-role').disabled = true;
  walkControls.hidden = false;
  walkFigure.hidden = !activeVisitor.role;
  walk = { distance: 0, paused: false, slow: false, zoom: false, last: null, frame: 0 };
  drawWalker(0,true);
  byId('pause').focus({ preventScroll: true });
  walk.frame = requestAnimationFrame(tickWalk);
}

function paintRitual(pose) {
  const role = activeVisitor.role;
  if (!role) return;
  const poses = ritualTracks[role];
  const x = currentVisit === 'hall' ? [12.5,31.5,50.5,69.5,88.5][selectedMat] : 58.5;
  ritualFigure.style.left = x+'%';
  ritualFigure.style.top = (currentVisit === 'hall' ? (pose < 4 ? 84 : 81.8) : 68.8)+'%';
  sprite(ritualFigure,byId('ritual-'+role),poses[pose],poses[0][3], currentVisit === 'hall' ? 275 : 167, x > 51);
  ritualFigure.hidden = false;
}

function updateVisit() {
  const title = currentVisit === 'hall' ? '大雄寶殿內' : destinations[currentVisit];
  byId('visit-title').textContent = title;
  for (const art of visit.querySelectorAll('img')) art.hidden = art.id !== 'art-'+currentVisit;
  for (const key of ['main','hall','zen']) byId(key+'-actions').hidden = currentVisit !== key;
  byId('bodhi').hidden = currentVisit !== 'zen';
  mats[0].parentElement.hidden = currentVisit !== 'hall';
  const hasRole = !!activeVisitor.role;
  byId('choose-ritual-role').hidden = hasRole || !['main','hall'].includes(currentVisit);
  byId('join').disabled = !hasRole || !!ritualPending || ritualComplete;
  byId('bow').disabled = !hasRole || selectedMat < 0 || !!ritualPending || ritualComplete;
  for (const [index,button] of mats.entries()) {
    button.disabled = !hasRole || !!ritualPending || ritualComplete;
    button.setAttribute('aria-pressed',String(selectedMat === index));
  }
  if (currentVisit === 'main') paintRitual(0);
  if (currentVisit === 'zen') paintBodhi();
}

function resetRitual() {
  cancelAnimationFrame(ritualFrame);
  ritualFrame = 0;
  selectedMat = -1;
  ritualPending = '';
  ritualComplete = false;
  ritualFigure.hidden = true;
  byId('visit-status').textContent = '';
}

function showVisit(id) {
  if (guide.open) guide.close();
  stopWalking();
  resetRitual();
  currentVisit = id;
  updateVisit();
  showScene(visit,byId('visit-title'));
}

function saveRitual(kind) {
  const record = readRecord();
  const time = Date.now();
  const action = { id: globalThis.crypto?.randomUUID?.() || time+'-'+Math.random().toString(36).slice(2), kind, time };
  if (kind === 'bow') action.mat = selectedMat + 1;
  try {
    localStorage.setItem(recordKey,JSON.stringify({ ...record,actions: [...record.actions,action] }));
    ritualComplete = true;
    byId('visit-status').textContent = record.actions.length
      ? '行持已記下，小菩提樹添了一片葉。'
      : '行持已記下，小菩提樹長出了新芽。';
  } catch {
    byId('visit-status').textContent = '行持未能儲存，請再試一次。';
  }
  ritualPending = '';
  updateVisit();
  paintRitual(kind === 'bow' ? 7 : 1);
}

function ritual(kind) {
  if (!activeVisitor.role || ritualPending || ritualComplete) return;
  ritualPending = kind;
  updateVisit();
  byId('visit-status').textContent = '';
  const stages = kind === 'bow' ? [[0,0],[280,1],[610,4],[950,5],[1370,6],[1840,7]] : [[0,0],[350,1],[610,2],[1060,3]];
  const start = performance.now();
  function advance(now) {
    const elapsed = now-start;
    const [,pose] = stages.findLast(([startAt]) => startAt <= elapsed) ?? stages[0];
    paintRitual(pose);
    if (elapsed >= stages.at(-1)[0]+220) {
      ritualFrame = 0;
      saveRitual(kind);
    } else {
      ritualFrame = requestAnimationFrame(advance);
    }
  }
  ritualFrame = requestAnimationFrame(advance);
}

function paintBodhi() {
  const count = readRecord().actions.length;
  const context = byId('bodhi').getContext('2d');
  const growth = Math.min(count,24);
  const height = 24+Math.sqrt(growth)*15;
  context.clearRect(0,0,176,114);
  context.strokeStyle = '#70543c';
  context.lineWidth = 3;
  context.lineCap = 'round';
  context.beginPath();
  context.moveTo(88,106);
  context.quadraticCurveTo(83,106-height*.62,89,106-height);
  context.stroke();
  for (let index=0; index<Math.min(count,90); index++) {
    const phase = index*2.4;
    const radius = Math.min(1,Math.sqrt(growth)*.19)*(8+index*.45);
    const x = 89+Math.cos(phase)*radius;
    const y = 108-height+Math.sin(phase)*radius*.78;
    context.strokeStyle = '#76573c';
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(87,Math.max(y+3,108-height*.6));
    context.lineTo(x,y);
    context.stroke();
    context.fillStyle = ['#547747','#708c4d','#9a9d53'][index%3];
    context.beginPath();
    context.ellipse(x,y,5.9,3.15,phase,0,Math.PI*2);
    context.fill();
  }
  byId('growth').textContent = count ? '已累積 '+count+' 次行持' : '小菩提樹苗';
}

for (const button of document.querySelectorAll('[data-enter]')) button.onclick = chooseVisitor;
byId('close').onclick = () => choose.close();
byId('skip').onclick = () => enterAs(emptyVisitor);
byId('back-gate').onclick = () => showScene(entrance,entrance.querySelector('.gate-hit'));
byId('back').onclick = () => { stopWalking(); showScene(corridor); };
for (const button of corridor.querySelectorAll('[data-guide]')) button.onclick = () => guide.showModal();
byId('close-guide').onclick = () => guide.close();
byId('wander').onclick = byId('guide-wander').onclick = showMap;
for (const button of document.querySelectorAll('[data-destination]')) {
  button.onclick = () => startDestination(button.dataset.destination);
}
byId('pause').onclick = () => {
  if (!walk) return;
  walk.paused = !walk.paused;
  byId('pause').textContent = walk.paused ? '繼續步行' : '停留';
  if (walk.paused) {
    cancelAnimationFrame(walk.frame);
    drawWalker(walk.distance,true);
  } else {
    walk.last = null;
    walk.frame = requestAnimationFrame(tickWalk);
  }
};
byId('pace').onclick = () => {
  if (!walk) return;
  walk.slow = !walk.slow;
  byId('pace').setAttribute('aria-pressed',String(walk.slow));
};
byId('zoom').onclick = () => {
  if (!walk) return;
  walk.zoom = !walk.zoom;
  byId('zoom').setAttribute('aria-pressed',String(walk.zoom));
  drawWalker(walk.distance,walk.paused);
};
byId('arrive').onclick = () => showVisit('main');
byId('back-map').onclick = () => { resetRitual(); showMap(); };
byId('choose-ritual-role').onclick = chooseVisitor;
byId('enter-hall').onclick = () => showVisit('hall');
byId('leave-hall').onclick = () => showVisit('main');
byId('join').onclick = () => ritual('join');
byId('bow').onclick = () => ritual('bow');
for (const button of mats) button.onclick = () => {
  selectedMat = Number(button.dataset.mat);
  updateVisit();
  paintRitual(0);
};
roleForm.onsubmit = event => {
  event.preventDefault();
  const role = roleForm.elements.role.value;
  if (!Object.hasOwn(roles,role)) return;
  profile = { role, name: shortName(byId('name').value) };
  let saved = true;
  try { localStorage.setItem(profileKey,JSON.stringify(profile)); }
  catch { saved = false; }
  enterAs(profile,saved);
};
