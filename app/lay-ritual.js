import * as THREE from 'three';

export function createLayRitual(shrineModel, cushionModel) {
  const stage = new THREE.Group();
  stage.name = '居士行持樣段';
  const hall = new THREE.Group();
  const meditationCushion = new THREE.Group();
  const figure = new THREE.Group();
  stage.add(hall, meditationCushion, figure);

  const material = color => new THREE.MeshStandardMaterial({ color, roughness: .86 });
  const stone = material(0x9a8d7c), floor = material(0xb9aa91);
  const lacquer = material(0x71392d), timber = material(0x4c3329);
  const plaster = material(0xbe935d), alcove = material(0x4e392e);
  const cushion = material(0xb3935e), selected = material(0xd3af6b);

  function mesh(parent, geometry, mat, x, y, z) {
    const part = new THREE.Mesh(geometry, mat);
    part.position.set(x, y, z);
    part.receiveShadow = true;
    part.castShadow = true;
    parent.add(part);
    return part;
  }

  function box(parent, size, at, mat) {
    return mesh(parent, new THREE.BoxGeometry(...size), mat, ...at);
  }

  const mats = [];
  const matRowZ = -.5;
  box(hall, [13,.14,14], [0,-.085,-.5], stone);
  for (let x=-5; x<=5; x++) for (let z=-5; z<=4; z++) {
    box(hall,[.99,.02,.99],[x,-.01,z],floor);
  }
  box(hall,[10,4.9,.22],[0,2.4,3.7],plaster);
  box(hall,[3.7,3.58,.23],[0,1.79,3.51],alcove);
  for (const x of [-4.15,-2.55,2.55,4.15]) {
    mesh(hall,new THREE.CylinderGeometry(.118,.14,4.8,16),lacquer,x,2.4,2.15);
    mesh(hall,new THREE.CylinderGeometry(.21,.24,.21,16),stone,x,.105,2.15);
  }
  box(hall,[9.1,.31,.29],[0,4.23,2.15],timber);
  box(hall,[3.85,.14,1.72],[0,.07,2.1],stone);
  if (shrineModel) {
    const shrine = shrineModel.clone();
    shrine.position.set(0,.14,2.2);
    shrine.rotation.y = Math.PI;
    hall.add(shrine);
  }
  for (const x of [-1.32,-.66,0,.66,1.32]) {
    mats.push(box(hall,[.56,.095,.55],[x,.048,matRowZ],cushion));
  }

  if (cushionModel) {
    const seat = cushionModel.clone();
    seat.position.set(0,0,-.36);
    meditationCushion.add(seat);
  } else {
    mesh(meditationCushion,new THREE.CylinderGeometry(.42,.45,.108,40),cushion,0,.054,-.36);
  }

  function place(pose, model, pad, waiting) {
    hall.visible = pose !== 'sit';
    meditationCushion.visible = !hall.visible;
    mats.forEach((mat,index) => { mat.material = pose === 'kneel' && pad === index ? selected : cushion; });
    figure.clear();
    figure.add(model);
    const chosen = mats[pad];
    // The model faces +Z. Hall figures face the statue at the back of the hall.
    figure.rotation.y = pose === 'sit' ? Math.PI : 0;
    if (pose === 'kneel') {
      figure.position.set(chosen.position.x, waiting ? 0 : .095, chosen.position.z - (waiting ? .68 : .13));
    } else if (pose === 'sit') {
      figure.position.set(0,.108,-.36);
    } else {
      // Leave clear floor between the standing figure and the front of the mat.
      figure.position.set(0,0,matRowZ-.75);
      figure.updateWorldMatrix(true,true);
      const floorY = figure.getWorldPosition(new THREE.Vector3()).y;
      figure.position.y += floorY - new THREE.Box3().setFromObject(figure,true).min.y;
    }
  }

  return { stage, mats, figure, place };
}
