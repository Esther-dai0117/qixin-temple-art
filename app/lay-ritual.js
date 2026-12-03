import * as THREE from 'three';

export function createLayRitual() {
  const stage = new THREE.Group();
  stage.name = '居士行持樣段';
  const hall = new THREE.Group();
  const garden = new THREE.Group();
  const figure = new THREE.Group();
  stage.add(hall, garden, figure);

  const material = color => new THREE.MeshStandardMaterial({ color, roughness: .86 });
  const stone = material(0x9a8d7c), floor = material(0xb9aa91);
  const lacquer = material(0x71392d), timber = material(0x4c3329);
  const plaster = material(0xbe935d), gold = material(0xb88a41);
  const cushion = material(0xb3935e), selected = material(0xd3af6b);
  const green = material(0x546d47), bark = material(0x584435);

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

  function oval(parent, size, at, mat) {
    const part = mesh(parent, new THREE.SphereGeometry(1, 24, 16), mat, ...at);
    part.scale.set(...size);
    return part;
  }

  const mats = [];
  box(hall, [13,.14,14], [0,-.085,-.5], stone);
  for (let x=-5; x<=5; x++) for (let z=-5; z<=4; z++) {
    box(hall,[.99,.02,.99],[x,-.01,z],floor);
  }
  box(hall,[10,4.9,.22],[0,2.4,3.7],plaster);
  for (const x of [-4.15,-2.55,2.55,4.15]) {
    mesh(hall,new THREE.CylinderGeometry(.118,.14,4.8,16),lacquer,x,2.4,2.15);
    mesh(hall,new THREE.CylinderGeometry(.21,.24,.21,16),stone,x,.105,2.15);
  }
  box(hall,[9.1,.31,.29],[0,4.23,2.15],timber);
  box(hall,[3.85,.24,1.72],[0,.12,2.1],stone);
  box(hall,[2.5,.65,1.0],[0,.57,2.21],timber);
  box(hall,[2.65,.12,1.12],[0,.939,2.21],lacquer);
  const statueZ = 2.35;
  oval(hall,[.77,.19,.36],[0,1.18,statueZ],gold);
  oval(hall,[.58,.23,.33],[0,1.42,statueZ],gold);
  oval(hall,[.37,.49,.25],[0,1.81,statueZ],gold);
  oval(hall,[.21,.27,.204],[0,2.38,statueZ],gold);
  oval(hall,[.105,.108,.11],[0,2.648,statueZ],gold);
  for (const x of [-1,1]) {
    oval(hall,[.083,.25,.100],[x*.33,1.66,statueZ-.027],gold).rotation.z = -x*.30;
    oval(hall,[.20,.069,.095],[x*.13,1.57,statueZ-.162],gold);
    oval(hall,[.045,.113,.05],[x*.193,2.33,statueZ-.013],gold);
  }
  oval(hall,[.043,.069,.037],[0,2.37,statueZ-.192],gold);
  mesh(hall,new THREE.TorusGeometry(.77,.036,10,48),gold,0,2.22,statueZ+.35);
  for (const x of [-.99,-.33,.33,.99]) {
    mats.push(box(hall,[.56,.095,.55],[x,.048,-.5],cushion));
  }

  box(garden,[14,.15,14],[0,-.075,0],green);
  mesh(garden,new THREE.CylinderGeometry(1.6,1.67,.09,48),stone,0,-.044,-.3);
  mesh(garden,new THREE.CylinderGeometry(.41,.70,4.3,15),bark,-.85,2.12,1.32).rotation.z = -.14;
  for (let i=0; i<7; i++) {
    const angle = i * Math.PI * 2 / 7;
    const branch = mesh(garden,new THREE.CylinderGeometry(.12,.20,2.5,9),bark,
      -.85+Math.cos(angle)*.77,3.05+i*.055,1.32+Math.sin(angle)*.77);
    branch.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),
      new THREE.Vector3(Math.cos(angle), .63, Math.sin(angle)).normalize());
    const leaves = material(i % 2 ? 0x5f7947 : 0x7d893e);
    oval(garden,[1.4,.83,1.37],[-.85+Math.cos(angle)*1.65,4.01+i*.08,1.32+Math.sin(angle)*1.65],leaves);
  }
  mesh(garden,new THREE.CylinderGeometry(.42,.45,.108,40),cushion,0,.054,-.36);

  function place(pose, model, pad, waiting) {
    hall.visible = pose !== 'sit';
    garden.visible = !hall.visible;
    mats.forEach((mat,index) => { mat.material = pose === 'kneel' && pad === index ? selected : cushion; });
    figure.clear();
    figure.add(model);
    const chosen = mats[pad];
    // The model faces +Z. Hall figures face the statue at the back of the hall.
    figure.rotation.y = pose === 'sit' ? Math.PI : 0;
    if (pose === 'kneel') {
      figure.position.set(chosen.position.x, waiting ? 0 : .095, chosen.position.z - (waiting ? .68 : .13));
    } else {
      figure.position.set(0,pose === 'sit' ? .108 : 0,pose === 'sit' ? -.36 : -.96);
    }
  }

  return { stage, mats, figure, place };
}
