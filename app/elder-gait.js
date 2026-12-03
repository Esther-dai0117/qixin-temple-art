import * as THREE from 'three';

export const WALK_SPEED = 0.78;
export const MAX_STEP = 0.48;
const STEP_LIFT = 0.12;
const STANCE_LEAD = 0.15;
const DOWN = new THREE.Vector3(0, -1, 0);
const UP = new THREE.Vector3(0, 1, 0);
const smooth = t => t * t * (3 - 2 * t);
const angleDelta = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));

export class ElderGait {
  constructor(root, model) {
    this.root = root;
    this.model = model;
    // 地形高度回調：groundHeight(x, z) -> y。預設平地（返回 0），
    // 有真 3D 石徑時由外部注入 pathGroundY，讓腳底貼到橋/台階高度。
    this.groundHeight = () => 0;
    this.sampleFootGround = false;
    this.legs = ['L', 'R'].map(side => {
      const thigh = model.getObjectByName('ElderThigh' + side);
      const shin = model.getObjectByName('ElderShin' + side);
      const foot = model.getObjectByName('ElderFoot' + side);
      if (![thigh, shin, foot].every(joint => joint?.isBone)) {
        throw new Error('老和尚下半身骨架不完整');
      }
      return {
        thigh, shin, foot, hip: thigh.position.clone(),
        upper: shin.position.length(), lower: foot.position.length(),
        restAnkle: thigh.position.clone().add(shin.position).add(foot.position),
        target: new THREE.Vector3(), yaw: 0,
      };
    });
    this.rate = 1;
    this.queue = [];
    this.nextFoot = 0;
    this.distance = 0;
    this.steps = 0;
    this.resetStance();
  }

  get busy() { return Boolean(this.step || this.queue.length); }

  // 給定水平座標，返回該處地面高度（用注入的 groundHeight，預設平地）
  groundAt(position) {
    return this.groundHeight(position.x, position.z);
  }

  ankleAt(leg, position, yaw, lead = 0) {
    const ankle = leg.restAnkle.clone().multiplyScalar(this.model.scale.x)
      .add(this.model.position).applyAxisAngle(UP, yaw).add(position)
      .add(new THREE.Vector3(Math.sin(yaw) * lead, 0, Math.cos(yaw) * lead));
    if (this.sampleFootGround) ankle.y += this.groundAt(ankle) - position.y;
    return ankle;
  }

  resetStance() {
    this.step = null;
    this.queue = [];
    this.resumePath = null;
    for (const leg of this.legs) {
      leg.target.copy(this.ankleAt(leg, this.root.position, this.root.rotation.y));
      leg.yaw = this.root.rotation.y;
    }
    this.pose();
  }

  // The foot target stays in world space until that foot begins its swing.
  pose() {
    this.model.updateWorldMatrix(true, false);
    const inverse = this.model.matrixWorld.clone().invert();
    const direction = new THREE.Vector3();
    const bend = new THREE.Vector3();
    const knee = new THREE.Vector3();
    const shinDirection = new THREE.Vector3();
    const inverseThigh = new THREE.Quaternion();
    const desiredFoot = new THREE.Quaternion();
    for (const leg of this.legs) {
      leg.thigh.position.copy(leg.hip);
      const hip = leg.thigh.position;
      const ankle = leg.target.clone().applyMatrix4(inverse);
      const reach = leg.upper + leg.lower - .0001;
      const horizontal = (hip.x - ankle.x) ** 2 + (hip.z - ankle.z) ** 2;
      const vertical = Math.sqrt(Math.max(0, reach ** 2 - horizontal));
      // Lower only enough to reach forward or rear contact. Straight legs
      // in the resting pose keep the approved robe silhouette.
      hip.y -= Math.max(0, hip.y - ankle.y - vertical);
      direction.subVectors(ankle, hip);
      const length = Math.min(direction.length(), reach);
      direction.normalize();
      const along = (leg.upper ** 2 - leg.lower ** 2 + length ** 2) / (2 * length);
      const height = Math.sqrt(Math.max(0, leg.upper ** 2 - along ** 2));
      bend.set(0, 0, 1).addScaledVector(direction, -direction.z).normalize();
      knee.copy(hip).addScaledVector(direction, along).addScaledVector(bend, height);
      leg.thigh.quaternion.setFromUnitVectors(DOWN, knee.clone().sub(hip).normalize());
      inverseThigh.copy(leg.thigh.quaternion).invert();
      shinDirection.subVectors(ankle, knee).normalize().applyQuaternion(inverseThigh);
      leg.shin.quaternion.setFromUnitVectors(DOWN, shinDirection);
      desiredFoot.setFromAxisAngle(UP, angleDelta(this.root.rotation.y, leg.yaw));
      leg.foot.quaternion.copy(leg.shin.quaternion).invert().multiply(inverseThigh).multiply(desiredFoot);
    }
  }

  addTurn(position, from, to) {
    const delta = angleDelta(from, to);
    const count = Math.ceil(Math.abs(delta) / (Math.PI / 5));
    for (let i = 1; i <= count; i++) {
      this.queue.push({ position, yaw: from + delta * i / count, duration: .27, lead: 0 });
    }
  }

  addStance(position, yaw, first = this.nextFoot) {
    for (const foot of [first, 1 - first]) {
      this.queue.push({ position, yaw, duration: .25, lead: 0, foot });
    }
  }

  walk(points) {
    if (this.busy) return false;
    this.resumePath = null;
    // 路徑點帶上地形高度：讓根節點與支撐腳落在真 3D 石徑/橋/台階的高度
    this.route = points.map(point => {
      const p = point.clone();
      p.y = this.groundAt(point);
      return p;
    });
    let yaw = this.root.rotation.y;
    for (let i = 1; i < points.length; i++) {
      const from = this.route[i - 1], to = this.route[i];
      const length = Math.hypot(to.x - from.x, to.z - from.z);
      if (length < .025) continue;
      const heading = Math.atan2(to.x - from.x, to.z - from.z);
      if (Math.abs(angleDelta(yaw, heading)) > .27) {
        const start = this.queue.length;
        this.addTurn(from, yaw, heading);
        for (const step of this.queue.slice(start)) step.routeIndex = i;
      }
      yaw = heading;
      const count = Math.ceil(length / MAX_STEP);
      for (let j = 1; j <= count; j++) {
        const position = from.clone().lerp(to, j / count);
        if (this.sampleFootGround) position.y = this.groundAt(position);
        this.queue.push({
          position, yaw,
          duration: Math.max(.16, length / count / WALK_SPEED),
          lead: STANCE_LEAD, routeIndex: i,
        });
      }
    }
    if (!this.queue.length) return false;
    this.addStance(this.route[this.route.length - 1], yaw);
    return true;
  }

  halt() {
    if (!this.busy) return false;
    const foot = this.step?.foot ?? this.nextFoot;
    const routeIndex = this.step?.routeIndex ?? this.queue[0]?.routeIndex;
    if (routeIndex !== undefined) this.resumePath = this.route.slice(routeIndex);
    this.step = null;
    this.queue = [];
    this.addStance(this.root.position.clone(), this.root.rotation.y, foot);
    return true;
  }

  resume() {
    if (this.busy || !this.resumePath?.length) return false;
    return this.walk([this.root.position.clone(), ...this.resumePath]);
  }

  turn(yaw) {
    if (this.busy) return false;
    const position = this.root.position.clone();
    this.addTurn(position, this.root.rotation.y, yaw);
    if (!this.queue.length) return false;
    this.addStance(position, yaw);
    return true;
  }

  update(seconds) {
    let remaining = seconds * this.rate;
    while (remaining > 0 && this.busy) {
      if (!this.step) {
        const command = this.queue.shift();
        const foot = command.foot ?? this.nextFoot;
        this.nextFoot = 1 - foot;
        const leg = this.legs[foot];
        this.step = {
          ...command, foot, elapsed: 0,
          rootFrom: this.root.position.clone(), yawFrom: this.root.rotation.y,
          footFrom: leg.target.clone(), footYawFrom: leg.yaw,
          footTo: this.ankleAt(leg, command.position, command.yaw, command.lead),
        };
      }
      const step = this.step;
      const duration = Math.min(remaining, step.duration - step.elapsed);
      const before = this.root.position.clone();
      step.elapsed += duration;
      remaining -= duration;
      const t = Math.min(1, step.elapsed / step.duration);
      this.root.position.lerpVectors(step.rootFrom, step.position, t);
      this.distance += before.distanceTo(this.root.position);
      this.root.rotation.y = step.yawFrom + angleDelta(step.yawFrom, step.yaw) * smooth(t);
      const leg = this.legs[step.foot];
      leg.target.lerpVectors(step.footFrom, step.footTo, smooth(t));
      leg.target.y += STEP_LIFT * Math.sin(Math.PI * t) ** 2;
      leg.yaw = step.footYawFrom + angleDelta(step.footYawFrom, step.yaw) * smooth(t);
      if (t >= 1 - 1e-8) {
        this.steps++;
        this.step = null;
      }
    }
    this.pose();
  }
}
