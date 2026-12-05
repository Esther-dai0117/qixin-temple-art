'use strict';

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
const walking = byId('walking');
const walkingView = byId('walking-view');
const walkingTitle = byId('walking-title');
const firstPerson = createTempleWalk(walkingView,walkingTitle);
const offering = createIncenseOffering(byId('incense-view'));
const ritualFigure = byId('ritual-figure');
const mats = [...document.querySelectorAll('[data-mat]')];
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
let incenseDone = false;
let incenseSavePending = false;
let incenseTimer = 0;
let visitGeneration = 0;
let sightDrag;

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
  for (const panel of [entrance,corridor,overview,walking,visit]) panel.hidden = panel !== scene;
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

function stopWalking() {
  if (walk) cancelAnimationFrame(walk.frame);
  walk = undefined;
  sightDrag = undefined;
  byId('look-hint').hidden = true;
  byId('pace').setAttribute('aria-pressed','false');
  byId('pause').textContent = '停留';
}

function tickWalk(now) {
  if (!walk || !walk.ready || walk.paused) return;
  const seconds = walk.last === null ? 0 : Math.min((now-walk.last)/1000,.06);
  walk.last = now;
  walk.distance = Math.min(firstPerson.distance,walk.distance+seconds*(walk.slow ? .66 : 1.32));
  firstPerson.paint(walk.distance);
  if (walk.distance >= firstPerson.distance) {
    showVisit('main');
  } else {
    walk.frame = requestAnimationFrame(tickWalk);
  }
}

async function startDestination(id) {
  if (id !== 'main') {
    showVisit(id);
    return;
  }
  if (guide.open) guide.close();
  stopWalking();
  incenseDone = incenseSavePending = false;
  firstPerson.reset();
  const trip = walk = { distance: 0, paused: false, slow: false, ready: false, last: null, frame: 0 };
  walkingTitle.textContent = '山門石階';
  showScene(walking,walkingTitle);
  try {
    await firstPerson.ready();
  } catch {
    if (walk === trip) walkingTitle.textContent = '沿途畫面未能載入，可直接抵達';
    return;
  }
  if (walk !== trip) return;
  trip.ready = true;
  firstPerson.paint(0);
  if (!trip.paused) trip.frame = requestAnimationFrame(tickWalk);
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
  const title = { hall: '大雄寶殿內', incense: '殿前香爐' }[currentVisit] ?? destinations[currentVisit];
  byId('visit-title').textContent = title;
  for (const art of visit.querySelectorAll('img')) art.hidden = art.id !== 'art-'+currentVisit;
  for (const key of ['main','hall','zen','incense']) byId(key+'-actions').hidden = currentVisit !== key;
  byId('bodhi').hidden = currentVisit !== 'zen';
  byId('incense-view').hidden = currentVisit !== 'incense';
  byId('censer').hidden = currentVisit !== 'main';
  byId('planted-incense').hidden = currentVisit !== 'main' || !incenseDone;
  mats[0].parentElement.hidden = currentVisit !== 'hall';
  const hasRole = !!activeVisitor.role;
  byId('choose-ritual-role').hidden = hasRole || !['main','hall'].includes(currentVisit);
  byId('join').disabled = !hasRole || !!ritualPending || ritualComplete;
  byId('bow').disabled = !hasRole || selectedMat < 0 || !!ritualPending || ritualComplete;
  for (const [index,button] of mats.entries()) {
    button.disabled = !hasRole || !!ritualPending || ritualComplete;
    button.setAttribute('aria-pressed',String(selectedMat === index));
  }
  if (currentVisit === 'zen') paintBodhi();
}

function resetRitual() {
  visitGeneration++;
  cancelAnimationFrame(ritualFrame);
  cancelAnimationFrame(incenseTimer);
  incenseTimer = 0;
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

function recordAction(kind) {
  const record = readRecord();
  const time = Date.now();
  const action = { id: globalThis.crypto?.randomUUID?.() || time+'-'+Math.random().toString(36).slice(2), kind, time };
  if (kind === 'bow') action.mat = selectedMat + 1;
  try {
    localStorage.setItem(recordKey,JSON.stringify({ ...record,actions: [...record.actions,action] }));
    byId('visit-status').textContent = record.actions.length
      ? '行持已記下，小菩提樹添了一片葉。'
      : '行持已記下，小菩提樹長出了新芽。';
    return true;
  } catch {
    byId('visit-status').textContent = '行持未能儲存，請再試一次。';
    return false;
  }
}

function saveRitual(kind) {
  ritualComplete = recordAction(kind);
  ritualPending = '';
  updateVisit();
  paintRitual(kind === 'bow' ? 7 : 1);
}

function saveIncense() {
  incenseDone = recordAction('incense');
  incenseSavePending = !incenseDone;
  const button = byId('offer-incense');
  button.disabled = incenseDone;
  button.textContent = incenseDone ? '已上三炷香' : '重試儲存';
}

async function openIncense() {
  showVisit('incense');
  const generation = visitGeneration;
  const button = byId('offer-incense');
  button.disabled = true;
  button.textContent = incenseDone ? '已上三炷香' : '點三炷香';
  try {
    await offering.ready();
  } catch {
    if (generation === visitGeneration) byId('visit-status').textContent = '香爐畫面未能載入。';
    return;
  }
  if (generation !== visitGeneration) return;
  offering.paint(incenseDone || incenseSavePending ? offering.duration : 0);
  button.disabled = incenseDone;
  if (incenseSavePending) button.textContent = '重試儲存';
}

function offerIncense() {
  if (currentVisit !== 'incense' || incenseDone || incenseTimer) return;
  if (incenseSavePending) { saveIncense(); return; }
  const button = byId('offer-incense');
  button.disabled = true;
  button.textContent = '正在上香';
  byId('visit-status').textContent = '';
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let elapsed = 0;
  let last;
  function advance(now) {
    if (last !== undefined) elapsed += Math.min((now-last)/1000,.1);
    last = now;
    const time = reducedMotion ? offering.duration : Math.min(elapsed*1.8,offering.duration);
    offering.paint(time);
    if (time >= offering.duration) { incenseTimer = 0; saveIncense(); }
    else incenseTimer = requestAnimationFrame(advance);
  }
  incenseTimer = requestAnimationFrame(advance);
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
  byId('look-hint').hidden = !walk.paused;
  byId('pause').textContent = walk.paused ? '繼續步行' : '停留';
  if (walk.paused) {
    cancelAnimationFrame(walk.frame);
    firstPerson.paint(walk.distance);
  } else {
    walk.last = null;
    if (walk.ready) walk.frame = requestAnimationFrame(tickWalk);
  }
};
byId('pace').onclick = () => {
  if (!walk) return;
  walk.slow = !walk.slow;
  byId('pace').setAttribute('aria-pressed',String(walk.slow));
};
byId('walk-back').onclick = showMap;
byId('arrive').onclick = () => showVisit('main');
function lookAround(dx,dy) {
  if (!walk?.ready) return;
  firstPerson.look(dx,dy);
  firstPerson.paint(walk.distance);
}
walkingView.addEventListener('pointerdown',event => {
  if (!walk?.ready || !event.isPrimary) return;
  sightDrag = { id: event.pointerId, x: event.clientX, y: event.clientY };
  walkingView.setPointerCapture(event.pointerId);
});
walkingView.addEventListener('pointermove',event => {
  if (sightDrag?.id !== event.pointerId) return;
  lookAround((sightDrag.x-event.clientX)/walkingView.clientWidth*.32,
    (sightDrag.y-event.clientY)/walkingView.clientHeight*.35);
  sightDrag.x = event.clientX;
  sightDrag.y = event.clientY;
});
walkingView.addEventListener('lostpointercapture',() => { sightDrag = undefined; });
walkingView.addEventListener('keydown',event => {
  const delta = { ArrowLeft: [-.045,0], ArrowRight: [.045,0], ArrowUp: [0,-.03], ArrowDown: [0,.03] }[event.key];
  if (!delta) return;
  event.preventDefault();
  lookAround(...delta);
});
new ResizeObserver(() => {
  if (walk?.ready) firstPerson.paint(walk.distance);
}).observe(walkingView);
byId('open-incense').onclick = byId('censer').onclick = openIncense;
byId('offer-incense').onclick = offerIncense;
byId('leave-incense').onclick = () => showVisit('main');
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
