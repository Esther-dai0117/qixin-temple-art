import * as THREE from 'three';

const SNOW = new THREE.Color('#e9edf0');
const RAIN_STONE = new THREE.Color('#a3afb1');
const SNOW_STONE = new THREE.Color('#dce2e4');
const EFFECT_AREA = 34;

function overcastSky() {
  const width = 128, height = 64;
  const pixels = new Uint8Array(width * height * 4);
  for (let y = 0; y < height; y++) {
    const elevation = (y+.5) / height;
    for (let x = 0; x < width; x++) {
      const opening = Math.max(0,Math.cos(x/width*Math.PI*2 + .7)) ** 6;
      const cloud = Math.exp(-((elevation-.64)**2) / .023);
      const shade = 61 + 85*THREE.MathUtils.smoothstep(elevation,.43,.86) + 101*cloud*opening;
      pixels.set([shade,shade+5,shade+10,255],(y*width+x)*4);
    }
  }
  const texture = new THREE.DataTexture(pixels,width,height);
  texture.mapping = THREE.EquirectangularReflectionMapping;
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.needsUpdate = true;
  return texture;
}

export function createTempleWeather(scene, temple, groundColors, { dampCourts = false } = {}) {
  const surfaces = new Map();
  let rainSky;
  temple.traverse(object => {
    if (!object.isMesh) return;
    const roof = /_roof(?:_|$)|^sui_eave_|^(bell_tower|hanshi|drum_tower|yingta)_top/.test(object.name);
    const paving = /^(terrain|temple_terrace_|main_hall_(court|approach)_|approach_(outer|inner)_|fenggan_deck_|visitor_path_|.*_steps_)/.test(object.name);
    if (!roof && !paving) return;
    const wetStone = paving && !/^(terrain$)|_retaining_courses$/.test(object.name);
    if (wetStone) object.receiveShadow = true;
    const variants = (Array.isArray(object.material) ? object.material : [object.material]).map(material => {
      // Roofs and paved areas may share materials with walls or timber elsewhere.
      const damp = dampCourts && wetStone && material.name === 'M_forecourt_stone';
      const key = `${material.uuid}:${roof}:${wetStone}:${damp}`;
      if (!surfaces.has(key)) {
        const surface = material.clone();
        surfaces.set(key, { surface, color: surface.color.clone(), roughness: surface.roughness,
          map: surface.map, envMap: surface.envMap, envMapIntensity: surface.envMapIntensity,
          roof, wetStone, damp });
      }
      return surfaces.get(key).surface;
    });
    object.material = Array.isArray(object.material) ? variants : variants[0];
  });

  const baseGround = groundColors?.array.slice();
  const layer = new THREE.Group();
  scene.add(layer);
  const rain = new THREE.LineSegments(new THREE.BufferGeometry(),new THREE.LineBasicMaterial({
    color: '#c6d9e8', transparent: true, opacity: .55, depthWrite: false,
  }));
  const snow = new THREE.Points(new THREE.BufferGeometry(),new THREE.PointsMaterial({
    color: '#f6fbff', size: .105, transparent: true, opacity: .9, depthWrite: false,
  }));
  const drops = makeParticles(rain, 520, 2);
  const flakes = makeParticles(snow, 330, 1);
  layer.add(rain,snow);
  let mode;

  function setWeather(next) {
    mode = next;
    rain.visible = next === 'rain';
    snow.visible = next === 'snow';
    if (next === 'rain' || (dampCourts && next === 'sunny')) rainSky ??= overcastSky();
    for (const { surface, color, roughness, map, envMap, envMapIntensity, roof, wetStone, damp } of surfaces.values()) {
      surface.color.copy(color);
      surface.roughness = roughness;
      const nextMap = roof && next === 'snow' ? null : map;
      if (surface.map !== nextMap) {
        surface.map = nextMap;
        surface.needsUpdate = true;
      }
      if (next === 'rain') {
        surface.color.multiply(RAIN_STONE);
        surface.roughness = roof ? .43 : wetStone ? .28 : roughness;
      }
      const reflective = (wetStone && next === 'rain') || (damp && next === 'sunny');
      const nextEnv = reflective ? rainSky : envMap;
      if (surface.envMap !== nextEnv) {
        surface.envMap = nextEnv;
        surface.needsUpdate = true;
      }
      surface.envMapIntensity = reflective ? next === 'rain' ? .72 : .25 : envMapIntensity;
      if (next === 'snow') {
        if (roof && map) surface.color.copy(SNOW_STONE);
        else if (color.r < .95) surface.color.lerp(SNOW_STONE,roof ? .68 : .52);
      }
    }
    if (baseGround) {
      const colors = groundColors.array;
      colors.set(baseGround);
      if (next === 'snow') {
        for (let index = 0; index < colors.length; index += 3) {
          const cover = .54 + .11 * Math.cos(index * .055);
          colors[index] = THREE.MathUtils.lerp(colors[index],SNOW.r,cover);
          colors[index+1] = THREE.MathUtils.lerp(colors[index+1],SNOW.g,cover);
          colors[index+2] = THREE.MathUtils.lerp(colors[index+2],SNOW.b,cover);
        }
      }
      groundColors.needsUpdate = true;
    }
  }

  function update(delta, center) {
    layer.visible = temple.visible;
    if (!layer.visible || mode !== 'rain' && mode !== 'snow') return;
    layer.position.copy(center);
    const raining = mode === 'rain';
    const { values, attribute } = raining ? drops : flakes;
    const stride = raining ? 6 : 3;
    for (let index = 0; index < values.length; index += stride) {
      const y = values[index+1] - delta * (raining ? 12 : 1.15 + (index % 7) * .09);
      values[index+1] = y < -6 ? y + 20 : y;
      values[index] += delta * (raining ? -.9 : .36 + Math.sin(y * .6 + index) * .32);
      if (values[index] > EFFECT_AREA / 2) values[index] -= EFFECT_AREA;
      if (values[index] < -EFFECT_AREA / 2) values[index] += EFFECT_AREA;
      if (raining) {
        values[index+3] = values[index] + .09;
        values[index+4] = values[index+1] + .9;
        values[index+5] = values[index+2];
      }
    }
    attribute.needsUpdate = true;
  }

  return { setWeather, update };
}

function makeParticles(effect, count, verticesPerParticle) {
  const values = new Float32Array(count * verticesPerParticle * 3);
  const attribute = new THREE.BufferAttribute(values,3).setUsage(THREE.DynamicDrawUsage);
  const stride = verticesPerParticle * 3;
  for (let index = 0; index < values.length; index += stride) {
    values[index] = (Math.random() - .5) * EFFECT_AREA;
    values[index+1] = Math.random() * 20 - 6;
    values[index+2] = (Math.random() - .5) * EFFECT_AREA;
  }
  effect.geometry.setAttribute('position',attribute);
  effect.frustumCulled = false;
  return { values, attribute };
}
