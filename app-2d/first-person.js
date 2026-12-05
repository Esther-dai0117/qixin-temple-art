'use strict';

function createTempleWalk(canvas, title) {
  const context = canvas.getContext('2d', { alpha: false });
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const views = [
    { name: '山門石階', image: document.querySelector('#entrance .art'), distance: 6.2, horizon: .43, center: .52, turn: .07 },
    { name: '山門連廊', image: document.getElementById('walk-corridor-art'), distance: 7.7, horizon: .43, center: .45, turn: -.05 },
    { name: '放生池畔', image: document.getElementById('walk-waterside-art'), distance: 8.8, horizon: .44, center: .61, turn: -.10 },
    { name: '大雄寶殿前', image: document.getElementById('art-main'), distance: 11.3, horizon: .43, center: .53, turn: 0 },
  ];
  const plaque = document.querySelector('#entrance .plaque');
  const distance = views.reduce((sum, view) => sum + view.distance, 0);
  let heading = 0;
  let pitch = 0;

  const smooth = value => value * value * (3 - 2 * value);
  const clamp = (value, min, max) => Math.max(min,Math.min(max,value));

  function draw(view, traveled, steps, opacity, turn = 0) {
    const { image, horizon } = view;
    if (!image.complete || !image.naturalWidth) return;
    const w = canvas.width;
    const h = canvas.height;
    // Move one crop of the illustration. A single scale keeps every line straight.
    const progress = clamp(traveled/view.distance,0,1);
    const push = reducedMotion.matches ? .12 : .12 + .32*progress;
    const fit = Math.max(w/image.naturalWidth,h/image.naturalHeight) * (1+push);
    const sourceWidth = w/fit, sourceHeight = h/fit;
    const sway = reducedMotion.matches ? 0 : Math.sin(steps * Math.PI) * .007;
    const bob = reducedMotion.matches ? 0 : (Math.cos(steps * Math.PI * 2) - 1) * .0035;
    const aim = clamp(view.center + view.turn * progress + heading + turn + sway,.29,.72);
    const centerX = clamp(image.naturalWidth * aim,sourceWidth/2,image.naturalWidth-sourceWidth/2);
    const top = clamp(image.naturalHeight*horizon+sourceHeight*(pitch+bob-horizon),
      0,image.naturalHeight-sourceHeight);
    context.globalAlpha = opacity;
    context.drawImage(view.art ?? image,centerX-sourceWidth/2,top,sourceWidth,sourceHeight,0,0,w,h);
    context.globalAlpha = 1;
  }

  function paint(position) {
    const bounds = canvas.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    const scale = Math.min(window.devicePixelRatio || 1,1.5);
    const width = Math.round(bounds.width*scale), height = Math.round(bounds.height*scale);
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    let offset = 0;
    for (const [index, view] of views.entries()) {
      const local = position-offset;
      offset += view.distance;
      if (local > view.distance && index < views.length-1) continue;
      const steps = position/.76;
      const next = views[index+1];
      const blend = next ? smooth(clamp((local-view.distance+1.25)/1.25,0,1)) : 0;
      context.fillStyle = '#5a4f3a';
      context.fillRect(0,0,canvas.width,canvas.height);
      draw(view,local,steps,1,blend*view.turn);
      if (blend) draw(next,0,steps,blend,(1-blend)*-view.turn);
      const label = blend > .63 ? next.name : view.name;
      if (title.textContent !== label) title.textContent = label;
      return;
    }
  }

  return {
    distance, paint,
    look(dx,dy) {
      heading = clamp(heading+dx,-.12,.12);
      pitch = clamp(pitch+dy,-.075,.075);
    },
    reset() { heading = pitch = 0; },
    async ready() {
      await Promise.all([...views.map(view => view.image),plaque].map(image => image.decode()));
      const gate = views[0];
      if (gate.art) return;
      const art = document.createElement('canvas');
      art.width = gate.image.naturalWidth;
      art.height = gate.image.naturalHeight;
      const paintGate = art.getContext('2d');
      const signWidth = art.width*.42, signHeight = art.height*.07;
      paintGate.drawImage(plaque, art.width*.528-signWidth/2, art.height*.3312-signHeight/2,
        signWidth,signHeight);
      paintGate.globalCompositeOperation = 'source-in';
      paintGate.fillStyle = '#d8b27a';
      paintGate.fillRect(0,0,art.width,art.height);
      paintGate.globalCompositeOperation = 'destination-over';
      paintGate.drawImage(gate.image,0,0);
      gate.art = art;
    },
  };
}
