const canvas=document.querySelector('canvas');
const ctx=canvas.getContext('2d');
const button=document.querySelector('button');
const duration=12, width=1672, height=941;
const smooth=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};
const beat=(t,start,end)=>smooth((t-start)/(end-start));
const art={};
const sources={court:'assets/incense-shot/court.jpg',grip:'assets/incense-shot/grip.png',release:'assets/incense-shot/release.png'};
let elapsed=0, playing=false, previous=0, animation=0;

function pose(t){
  const reach=beat(t,.7,4.0), press=beat(t,4.35,5.85), leave=beat(t,6.65,8.85);
  return {
    x:1770-1044*reach+1110*leave,
    y:540-309*reach+90*press-96*Math.sin(Math.PI*leave)+197*leave,
    scale:.46-.16*reach+.13*leave,
    angle:.22-.14*reach+.022*press+.15*leave,
    press,leave
  };
}
function smoke(x,y,t,strength,lean){
  ctx.save();ctx.lineCap='round';
  // Draw contiguous, expanding whorls, fading each segment with its age.
  for(let strand=0;strand<4;strand++){
    let px=x,py=y;
    for(let i=1;i<=36;i++){
      const u=i/36;
      const drift=u*(3+20*u)*Math.sin(2.3*t-6.7*u+strand*.22);
      const nx=x+drift+u*u*32+lean*u,ny=y-u*(109+strand*3.4);
      ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(nx,ny);
      ctx.strokeStyle='rgba(219,223,216,'+strength*.07*Math.pow(1-u,.8)+')';
      ctx.lineWidth=(1.3+u*7)*(1+strand*.08);ctx.stroke();
      px=nx;py=ny;
    }
  }
  ctx.restore();
}
function incense(t,grip){
  const planted=t>=5.85;
  const p=planted?pose(5.85):grip;
  const size=p.scale/.30, tilt=planted?0:(1-beat(t,2,5.82))*.19;
  ctx.save();ctx.translate(p.x,p.y);ctx.rotate(tilt);ctx.scale(size,size);
  for(let i=-1;i<=1;i++){
    const x=i*3,head=x+i*3.2,tip=-133+2*i,foot=76-3*i;
    // The lowest few millimetres disappear into the ash during insertion.
    const end=Math.min(foot,(391-p.y)/size);
    const bottom=p.press>.5?end:foot;
    ctx.beginPath();ctx.moveTo(x,bottom);ctx.lineTo(head,tip);
    ctx.lineWidth=2.8;ctx.strokeStyle='#533824';ctx.stroke();
    ctx.beginPath();ctx.moveTo(x-.5,bottom);ctx.lineTo(head-.55,tip);
    ctx.lineWidth=.9;ctx.strokeStyle='#bf9260';ctx.stroke();
    ctx.beginPath();ctx.arc(head,tip,1.9,0,Math.PI*2);
    ctx.fillStyle='#f69a54';ctx.fill();
    smoke(head,tip-2,t+i*.11,.85,planted?0:8);
  }
  ctx.restore();
}
function sleeve(img){
  const w=img.naturalWidth,h=img.naturalHeight;
  ctx.drawImage(img,-41,-477);
  // Continue the cropped sleeve beyond the frame. Mirror at its cut edge to
  // retain the seam's lighting, weave and silhouette through the whole reach.
  ctx.save();ctx.translate(2*w-41,-477);ctx.scale(-1,1);ctx.drawImage(img,0,0);ctx.restore();
}
function hand(t,p){
  if(t<.7||p.leave>=1)return;
  ctx.save();ctx.translate(p.x,p.y);ctx.rotate(p.angle);ctx.scale(p.scale,p.scale);
  const open=beat(t,6.12,6.38);
  if(open<1)sleeve(art.grip);
  if(open>0){ctx.globalAlpha=open;sleeve(art.release);}
  ctx.restore();
}
function paint(t){
  const p=pose(t);
  ctx.setTransform(canvas.width/width,0,0,canvas.height/height,0,0);
  ctx.save();
  const push=beat(t,0,9),zoom=1.018+.067*push;
  ctx.translate(742,390);ctx.scale(zoom,zoom);ctx.translate(-742,-390);
  ctx.drawImage(art.court,0,0,width,height);
  incense(t,p);hand(t,p);
  ctx.restore();
}
function tick(now){
  if(!playing)return;
  if(!document.hidden && previous)elapsed+=Math.min(.1,(now-previous)/1000);
  previous=now;elapsed=Math.min(duration,elapsed);paint(elapsed);
  if(elapsed>=duration){playing=false;button.textContent='重看';}
  else animation=requestAnimationFrame(tick);
}
button.onclick=()=>{
  if(playing){cancelAnimationFrame(animation);playing=false;button.textContent='继续';return;}
  if(elapsed>=duration)elapsed=0;
  previous=0;playing=true;button.textContent='暂停';animation=requestAnimationFrame(tick);
};
Promise.all(['court','grip','release'].map(async key=>{
  const img=new Image();img.src=sources[key];
  await img.decode();art[key]=img;
})).then(()=>{paint(0);button.disabled=false;button.textContent='上香';})
.catch(()=>{button.textContent='原画载入失败';});
