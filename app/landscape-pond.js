import * as THREE from 'three';

const SEASON_COLORS = {
  spring: ['#8d9d54','#72894e','#899950','#e1a9a1'],
  summer: ['#809a51','#5d8146','#82904b','#df96a4'],
  autumn: ['#b39a59','#997846','#b0884c','#d1a65d'],
  winter: ['#9b835e','#7e6c53','#806946','#b1936e'],
};
const LOTUS_MATERIALS = ['M_pond_lotus_0','M_pond_lotus_1','M_pond_bloom_0','M_pond_bloom_1'];

export function createPondDetails(temple) {
  const pond = temple.getObjectByName('pond');
  const water = temple.getObjectByName('pond_water');
  const changes = new Map();
  const fish = [];
  const ripples = [];
  const position = new THREE.Vector3();
  let time = 0;
  if (pond && water) {
    pond.getWorldPosition(position);
    pond.traverse(object => {
      if (!object.isMesh) return;
      for (const material of [object.material].flat()) {
        const index = LOTUS_MATERIALS.indexOf(material.name);
        if (index !== -1) changes.set(material,index);
      }
    });
    for (let index = 0; index < 3; index++) {
      const koi = pond.getObjectByName('pond_koi_' + index);
      if (koi) fish.push({ koi, home: koi.position.clone(), phase: index * 2.1 });
      const ring = new THREE.Mesh(new THREE.RingGeometry(.965,1,52,1,.5,5.2),
        new THREE.MeshBasicMaterial({color:'#d1d9b5',transparent:true,opacity:0,depthWrite:false}));
      ring.rotation.x = -Math.PI / 2;
      ring.position.set(.58,water.position.y+.004+index*.0005,.25);
      ring.renderOrder = 1;
      pond.add(ring);
      ripples.push(ring);
    }
  }

  function setSeason(season) {
    for (const [material,index] of changes) material.color.set(SEASON_COLORS[season][index]);
  }

  function update(delta, eye) {
    if (!temple.visible || eye.distanceToSquared(position) > 27**2) return;
    time += delta;
    for (const {koi,home,phase} of fish) {
      const angle = time*.4 + phase;
      koi.position.set(home.x + .52*Math.cos(angle),home.y,home.z + .36*Math.sin(angle));
      koi.rotation.y = Math.atan2(-.36*Math.cos(angle),-.52*Math.sin(angle));
    }
    ripples.forEach((ring,index) => {
      const progress = (time*.34 + index/3) % 1;
      ring.scale.setScalar(.11+progress*.88);
      ring.material.opacity = .22*Math.sin(progress*Math.PI);
    });
  }

  return { setSeason, update };
}
