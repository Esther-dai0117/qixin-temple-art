// Coordinates are in the original autumn panel's 512 × 768 portrait frame.
const files = {
  gate: 'assets/autumn-film/gate.jpg',
  hall: 'assets/autumn-film/hall.jpg',
  censer: '../maps/censer-reference.jpg',
  visitor: '../characters/laypeople/ritual-woman-hall.png'
};
const canvas = document.querySelector('canvas');
const ctx = canvas.getContext('2d');
const button = document.querySelector('button');
const place = document.querySelector('#place');
const art = {};
const clamp = x => Math.max(0, Math.min(1, x));
const ease = x => { x = clamp(x); return x*x*(3-2*x); };
const mix = (a,b,p) => a+(b-a)*p;
const TAU = Math.PI*2;
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let phase = 'loading', time = 0, air = 0, last = 0;

function resize() {
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(devicePixelRatio || 1, 2);
  canvas.width = Math.max(1, Math.round(rect.width*dpr));
  canvas.height = Math.max(1, Math.round(rect.height*dpr));
  ctx.setTransform(canvas.width/512,0,0,canvas.height/768,0,0);
}
new ResizeObserver(resize).observe(canvas);

function zoom(image, scale, x, y, sway=0) {
  ctx.drawImage(image,x*(1-scale)+sway,y*(1-scale),512*scale,768*scale);
}
function gate(p) {
  const s = 1.025 + 1.8*p*p;
  const sway = still ? 0 : Math.sin(p*8)*4*p;
  ctx.save();
  ctx.translate(263+sway,439);
  ctx.scale(s,s);
  ctx.translate(-263,-439);
  ctx.drawImage(art.gate,0,0);
  // Composite the view through the door at a second, more distant depth.
  ctx.save();
  const portal = new Path2D('M200 328 L180 317 L351 317 L338 328 L338 547 L200 547 Z');
  ctx.clip(portal);
  const depth = 1/(1+.36*p);
  ctx.translate(263,439); ctx.scale(depth,depth); ctx.translate(-263,-439);
  const border = 27*p;
  ctx.drawImage(art.gate,200,317,138,230,200-border,317-border,138+2*border,230+2*border);
  ctx.restore();
  ctx.restore();
}
function leaves(t, opacity) {
  if (still) return;
  ctx.save(); ctx.globalAlpha *= opacity;
  // A perspective camera projects rotating leaf silhouettes at different depths.
  for(let i=0;i<10;i++){
    const z=1.2+(i*0.73)%2.8, f=1.7/z, cycle=(t*(19/z)+i*83)%950;
    const x=256+((i*137)%680-340+Math.sin(t*.57+i)*21)*f;
    const y=-70+cycle;
    ctx.save();ctx.translate(x,y);ctx.rotate(Math.sin(i+t*.7)*.9+.45);
    ctx.scale(f*(.25+.75*Math.abs(Math.cos(t+i))),f);
    ctx.fillStyle=['#b36d30','#daaa54','#9d5127'][i%3];
    ctx.fill(new Path2D('M-5 0 Q-1 -5 6 -2 Q3 3 -5 0'));
    ctx.restore();
  }
  ctx.restore();
}
function courtyard(p) {
  zoom(art.hall,1.025+.57*ease(p),268,470,still ? 0 : 1.7*Math.sin(p*9));
}
function ellipse(x,y,rx,ry,fill) {
  ctx.fillStyle=fill;ctx.beginPath();ctx.ellipse(x,y,rx,ry,0,0,TAU);ctx.fill();
}
function shape(path,fill,stroke,width=1) {
  const p=new Path2D(path);
  if(fill){ctx.fillStyle=fill;ctx.fill(p);}
  if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke(p);}
}
function closeup() {
  // Align the enlarged bronze vessel with the censer on the courtyard axis.
  zoom(art.hall,1.9,281,422);
  const shadow=ctx.createRadialGradient(279,573,1,279,573,99);
  shadow.addColorStop(0,'rgba(45,30,21,.5)');shadow.addColorStop(1,'rgba(45,30,21,0)');
  ctx.save();ctx.translate(0,573);ctx.scale(1,.15);ctx.translate(0,-573);ellipse(279,573,102,102,shadow);ctx.restore();
  ctx.save();
  ctx.translate(92,358);
  ctx.scale(1.05,1.05);
  // Cropped original bronze body; the handles continue above the source crop.
  const silhouette=new Path2D('M54 0 L84 0 Q99 10 91 34 Q125 13 204 19 Q249 19 264 30 Q258 7 269 0 L295 0 L295 14 Q278 5 282 32 Q289 60 274 70 Q292 100 264 128 L257 159 Q255 169 247 170 Q270 165 270 180 L269 195 Q192 220 88 199 L87 178 Q90 168 102 168 Q89 167 92 155 L89 129 Q64 102 82 69 Q64 61 69 39 Q77 8 66 14 Q55 15 54 0 Z');
  silhouette.addPath(new Path2D('M119 139 Q136 145 153 146 L158 165 Q136 164 118 168 Q123 153 119 139 Z M196 146 Q213 146 231 137 Q230 154 240 169 Q220 165 193 165 Z M89 43 Q88 56 92 63 Q81 63 84 47 Z M267 42 Q274 43 272 55 Q270 63 264 63 Z'));
  ctx.clip(silhouette,'evenodd');
  ctx.drawImage(art.censer,0,0);
  ctx.restore();
  // Cover the photograph's clipped handle ends with their curled bronze tips.
  for(const [x,flip] of [[165,1],[387,-1]]){
    ctx.save();ctx.translate(x,359);ctx.scale(flip,1);
    shape('M-10 1 C-12 -9 -22 -14 -19 -24 C-17 -36 1 -36 7 -23 C11 -14 9 -7 12 1', '#957247','#5d472d',1.5);
    shape('M-14 -22 Q-13 -30 -6 -27 Q1 -23 -3 -19 Q-7 -16 -9 -21',null,'#d4b783',2);ctx.restore();
  }
}
function hands(x,y,open) {
  for(const flip of [-1,1]){
    ctx.save();ctx.translate(x+flip*(7+open*21),y+open*12);ctx.scale(flip,1);
    const skin=ctx.createLinearGradient(0,0,38,27);
    skin.addColorStop(0,'#ecd0a7');skin.addColorStop(.64,'#c99a74');skin.addColorStop(1,'#a47859');
    shape('M76 72 C60 57 46 48 38 34 C37 23 34 12 26 7 L10 -5 Q4 -8 1 -4 Q-1 0 4 5 L15 14 L4 11 Q-4 9 -5 14 Q-5 19 2 21 L13 26 Q0 20 -2 25 Q-3 29 3 32 L18 39 Q7 35 7 40 Q8 45 19 49 L30 53 L57 84 Z',skin,'#89684f',1.15);
    shape('M14 14 Q21 16 26 21 M13 26 L23 30 M18 39 L26 42',null,'#aa8060',.9);
    const robe=ctx.createLinearGradient(34,61,123,95);
    robe.addColorStop(0,'#a09482');robe.addColorStop(.38,'#766e64');robe.addColorStop(.72,'#958b7b');robe.addColorStop(1,'#554e46');
    const sleeve='M32 62 Q48 54 57 38 Q97 66 146 107 L335 240 L355 350 L146 220 Q95 149 46 99 Z';
    shape(sleeve,robe,'#5c554a',1.5);
    ctx.save();ctx.clip(new Path2D(sleeve));ctx.translate(36,48);ctx.rotate(-.83);
    // Use the figure's painted folds and brocade for the first-person sleeves.
    ctx.drawImage(art.visitor,132,267,81,140,-73,-20,160,489);
    ctx.globalAlpha=.23;ctx.fillStyle=robe;ctx.fillRect(-73,-20,160,489);ctx.restore();
    shape('M4 -4 Q9 -2 10 1 Q8 3 4 1 Z','#eed5b7');
    shape('M35 66 Q49 61 61 43 M49 91 Q63 88 74 74 M68 105 Q108 145 124 183',null,'#b4a794',1.3);
    ctx.restore();
  }
}
function offering(t) {
  const rise=ease(t/1.9), insert=ease((t-2.1)/1.45), release=ease((t-3.65)/1.4);
  const base=mix(994,344,rise)+54*insert, x=277;
  for(let i=-1;i<=1;i++){
    const bx=x+i*5, tx=bx+i*2, top=base-115;
    ctx.lineWidth=2.4;ctx.strokeStyle='#7f5632';ctx.beginPath();
    ctx.moveTo(bx,Math.min(base,398) + (1-insert)*Math.max(0,base-398));ctx.lineTo(tx,top);ctx.stroke();
    ellipse(tx,top,1.6,2.1,'#ee9456');
    if(t>2){
      const alpha=ease((t-2)/1.7);
      for(let k=0;k<3;k++){
        ctx.beginPath();
        for(let n=0;n<=36;n++){
          const u=n/36, sy=top-2-u*(61+9*k);
          const sx=tx+u*(Math.sin(air*1.13-u*6+i*.7+k*.35)*10+u*10);
          if(n)ctx.lineTo(sx,sy);else ctx.moveTo(sx,sy);
        }
        const mist=ctx.createLinearGradient(tx,top,tx,top-77);
        mist.addColorStop(0,'rgba(250,244,223,'+(.29*alpha)+')');mist.addColorStop(1,'rgba(250,244,223,0)');
        ctx.strokeStyle=mist;ctx.lineWidth=1+k*.8;ctx.stroke();
      }
    }
  }
  if(release<1)hands(x,base-53+release*488,release);
}
function worship(t) {
  courtyard(.52);
  ctx.save();ctx.translate(217,634);ctx.rotate(-.035);
  ellipse(0,0,81,20,'#746048');ellipse(0,-3,81,19,'#b79a6f');
  for(let r=76;r>4;r-=4){ctx.strokeStyle='#917855';ctx.lineWidth=.8;ctx.beginPath();ctx.ellipse(0,-3,r,r*.22,0,0,TAU);ctx.stroke();}
  ctx.restore();
  const frames=[0,1,2,3,4,5,6,7,5,4,1], times=[0,.7,1.25,1.85,2.45,3,3.7,5.2,5.8,6.3,6.85];
  let index=times.filter(start=>t>=start).length-1;
  index=Math.max(0,index);
  const draw=(frame,alpha)=>{
    const col=frame%4,row=Math.floor(frame/4);
    ctx.save();ctx.globalAlpha*=alpha;ctx.drawImage(art.visitor,col*330,row*440,330,440,115,377,203,271);ctx.restore();
  };
  const blend=index ? ease((t-times[index])/.17) : 1;
  if(blend<1)draw(frames[index-1],1-blend);
  draw(frames[index],blend);
}
const WALK=8.4, OFFER=7.6, END=15.6;
function render() {
  if(!art.gate || phase==='loading')return;
  ctx.save();ctx.clearRect(0,0,512,768);
  if(phase==='ready'||phase==='walking'){
    gate(ease(time/4.5));
    if(time>3.5){ctx.save();ctx.globalAlpha=ease((time-3.5)/1.1);courtyard((time-3.5)/4.9);ctx.restore();}
    leaves(air,.68);
  }else{
    closeup();
    offering(phase==='waiting' ? -1 : time);
    if(time>OFFER && phase!=='waiting'){
      ctx.save();ctx.globalAlpha=ease((time-OFFER)/.85);worship(Math.max(0,time-OFFER));ctx.restore();
    }
  }
  if(phase==='walking' && time>WALK-1){
    ctx.save();ctx.globalAlpha=ease(time-WALK+1);closeup();ctx.restore();
  }
  ctx.restore();
}
function setPhase(next,label,action) {
  phase=next;place.textContent=label;button.hidden=!action;
  if(action){button.textContent=action;button.disabled=false;}
}
button.addEventListener('click',()=>{
  time=0;
  if(phase==='ready'||phase==='done')setPhase('walking','穿过山门','');
  else if(phase==='waiting')setPhase('offering','殿前 · 上香','');
});
function tick(now) {
  const dt=document.hidden ? 0 : Math.min((now-(last||now))/1000,.12);
  last=now;air+=dt;
  if(phase==='walking'){
    time+=dt;if(time>=WALK){time=0;setPhase('waiting','大雄宝殿','拈香入炉');}
  }else if(phase==='offering'){
    time+=dt;if(time>=OFFER && place.textContent!=='殿前 · 礼拜')place.textContent='殿前 · 礼拜';
    if(time>=END){time=END;setPhase('done','礼毕','再走一遍');}
  }
  render();requestAnimationFrame(tick);
}
Promise.all(Object.entries(files).map(async ([key,url])=>{
  const img=new Image();img.src=url;await img.decode();art[key]=img;
})).then(()=>{resize();setPhase('ready','山门外','步入山门');requestAnimationFrame(tick);})
  .catch(()=>{place.textContent='原画载入失败，请重新打开';button.hidden=true;});
