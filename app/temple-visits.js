const MAX_LAMPS = 6;

export function setupTempleVisits({ readRecord, appendAction, appendLamps, removeLamp, setSound, strike, lightIncense, performRitual }) {
  const dialog = document.getElementById('visit');
  const title = document.getElementById('visit-title');
  const feedback = document.getElementById('visit-feedback');
  const wishForm = document.getElementById('wish-form');
  const bell = document.getElementById('strike-bell');
  const sound = document.getElementById('bell-sound');
  const readings = dialog.querySelectorAll('[data-reading]');
  const lampForm = document.getElementById('lamp-form');
  const names = document.getElementById('lamp-names');
  const addName = document.getElementById('add-lamp-name');
  const lamps = document.getElementById('lamp-records');
  let bellPending = false;
  let bellStruck = false;
  let activeVisit;
  const saveFailed = '紀錄未能儲存，請再試一次。';

  document.getElementById('visit-close').onclick = () => dialog.close();
  document.getElementById('visit-incense').onclick = () => {
    dialog.close();
    lightIncense();
  };
  for (const [id,pose] of [['visit-palms','palms'],['visit-kneel','kneel'],['meditate','sit']]) {
    document.getElementById(id).onclick = () => {
      dialog.close();
      void performRitual(pose);
    };
  }

  wishForm.onsubmit = event => {
    event.preventDefault();
    const button = wishForm.querySelector('button');
    if (button.disabled) return;
    const note = wishForm.elements.wish.value.trim();
    if (!appendAction('wish', { note })) { feedback.textContent = saveFailed; return; }
    wishForm.reset();
    button.disabled = true;
    feedback.textContent = '願已許下，小菩提樹記下了這次行持。';
  };

  function updateSound() {
    const enabled = readRecord().sound !== false;
    sound.textContent = enabled ? '鐘聲：開' : '鐘聲：關';
    sound.setAttribute('aria-pressed', String(enabled));
  }

  sound.onclick = () => {
    if (!setSound(readRecord().sound === false)) { feedback.textContent = saveFailed; return; }
    updateSound();
  };
  bell.onclick = async () => {
    if (bell.disabled) return;
    bell.disabled = bellPending = true;
    if (!bellStruck) {
      await strike(readRecord().sound !== false);
      bellStruck = true;
    }
    const saved = appendAction('bell');
    bellPending = false;
    bell.disabled = saved;
    bell.textContent = saved ? '已撞鐘' : '重試儲存';
    if (activeVisit === 'bell') feedback.textContent = saved ? '鐘聲已落，小菩提樹記下了這次行持。' : saveFailed;
  };

  for (const button of readings) {
    button.onclick = () => {
      if (button.disabled) return;
      const title = button.closest('details').querySelector('summary').textContent;
      if (!appendAction('reading', { title })) { feedback.textContent = saveFailed; return; }
      button.disabled = true;
      button.textContent = '已讀畢';
      feedback.textContent = '讀經圓滿，小菩提樹記下了這次行持。';
    };
  }

  function addLampName() {
    if (names.childElementCount >= MAX_LAMPS) return;
    const label = document.createElement('label');
    label.textContent = '思念的人 ' + (names.childElementCount + 1);
    const input = document.createElement('input');
    input.maxLength = 60;
    input.autocomplete = 'off';
    label.append(input);
    names.append(label);
    addName.disabled = names.childElementCount === MAX_LAMPS;
    return input;
  }

  function renderLamps() {
    lamps.replaceChildren();
    for (const lamp of readRecord().lamps.slice().reverse()) {
      const item = document.createElement('li');
      item.textContent = lamp.note || '無名燈';
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = '移除';
      button.setAttribute('aria-label', `移除「${item.textContent}」的燈`);
      button.onclick = () => {
        if (!window.confirm('要移除這盞燈和名字嗎？')) return;
        if (!removeLamp(lamp.id)) { feedback.textContent = saveFailed; return; }
        renderLamps();
        feedback.textContent = '已移除這盞燈。';
      };
      item.append(button);
      lamps.append(item);
    }
  }

  addName.onclick = () => addLampName()?.focus();
  lampForm.onsubmit = event => {
    event.preventDefault();
    const notes = [...names.querySelectorAll('input')].map(input => input.value.trim()).filter(Boolean);
    if (!notes.length) { feedback.textContent = '請輸入至少一位思念的人的名字。'; return; }
    if (!appendLamps(notes)) { feedback.textContent = saveFailed; return; }
    names.replaceChildren();
    addLampName();
    renderLamps();
    feedback.textContent = `已留下 ${notes.length} 盞燈。`;
  };

  return (key, name) => {
    activeVisit = key;
    title.textContent = name;
    feedback.textContent = '';
    for (const section of dialog.querySelectorAll('[data-visit]')) section.hidden = section.dataset.visit !== key;
    if (key === 'pond') wishForm.querySelector('button').disabled = false;
    if (key === 'bell') {
      if (!bellPending && bell.textContent !== '重試儲存') {
        bellStruck = false;
        bell.disabled = false;
        bell.textContent = '撞鐘';
      }
      updateSound();
    }
    if (key === 'library') for (const button of readings) {
      button.disabled = false;
      button.textContent = '讀畢';
      button.closest('details').open = false;
    }
    if (key === 'memorial') {
      if (!names.childElementCount) addLampName();
      renderLamps();
    }
    dialog.showModal();
  };
}

let audioContext;

export function playTempleBell() {
  const Audio = window.AudioContext || window.webkitAudioContext;
  if (!Audio) return;
  try {
    audioContext ||= new Audio();
    void audioContext.resume().catch(() => {});
    const now = audioContext.currentTime;
    for (const [frequency, volume, decay] of [[151,.19,3.6],[302,.11,2.8],[412,.062,2.1],[625,.039,1.2],[811,.032,.8],[1117,.024,.42]]) {
      const tone = audioContext.createOscillator();
      const envelope = audioContext.createGain();
      tone.frequency.value = frequency;
      envelope.gain.setValueAtTime(.0001, now);
      envelope.gain.exponentialRampToValueAtTime(volume, now + .015);
      envelope.gain.exponentialRampToValueAtTime(.0001, now + decay);
      tone.connect(envelope).connect(audioContext.destination);
      tone.start(now);
      tone.stop(now + decay + .02);
    }
  } catch (error) {
    console.warn('鐘聲無法播放。', error);
  }
}
