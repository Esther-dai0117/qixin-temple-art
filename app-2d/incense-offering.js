'use strict';

function createIncenseOffering(canvas) {
  const context = canvas.getContext('2d');
  const court = document.getElementById('incense-court-art');
  const width = 1672, height = 941;
  const duration = 4.2;
  const smoothstep = progress => {
    const fraction = Math.max(0,Math.min(1,progress));
    return fraction*fraction*(3-2*fraction);
  };

  function smoke(x,y,time) {
    context.lineCap = 'round';
    for (let strand=0; strand<3; strand++) {
      let previousX = x, previousY = y;
      for (let step=1; step<=30; step++) {
        const age = step/30;
        const nextX = x+Math.sin(2*time-7*age+strand*.25)*20*age+18*age*age;
        const nextY = y-age*(103+strand*4);
        context.beginPath();
        context.moveTo(previousX,previousY);
        context.lineTo(nextX,nextY);
        context.strokeStyle = `rgba(227,226,212,${.088*(1-age)})`;
        context.lineWidth = 1+6*age;
        context.stroke();
        previousX = nextX;
        previousY = nextY;
      }
    }
  }

  function paint(time) {
    if (!court.complete || !court.naturalWidth) return;
    const scale = canvas.height/height;
    context.setTransform(scale,0,0,scale,-280*scale,0);
    context.drawImage(court,0,0,width,height);
    if (time <= .12) return;
    const insertion = smoothstep((time-1.65)/.85);
    const approach = smoothstep((time-.12)/1.5);
    const ashSurface = 391;
    const foot = 176+(ashSurface-176)*approach-29*(1-insertion)*approach;
    context.save();
    context.globalAlpha = smoothstep((time-.12)/.22);
    for (let index=-1; index<=1; index++) {
      const x = 742+index*9;
      const tip = foot-143+index*4;
      context.beginPath();
      context.moveTo(x,foot);
      context.lineTo(x+index*3,tip);
      context.lineWidth = 2.9;
      context.strokeStyle = '#543722';
      context.stroke();
      context.beginPath();
      context.arc(x+index*3,tip,1.9,0,Math.PI*2);
      context.fillStyle = '#ee974d';
      context.fill();
      smoke(x+index*3,tip-2,time+index*.11);
    }
    context.restore();
  }

  return { paint, duration, ready: () => court.decode() };
}
