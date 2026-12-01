"""Add a lower-body skin to the original, single-mesh elder GLB."""
import json
import struct
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:])
raw = source.read_bytes()
magic, version, _ = struct.unpack_from('<4sII', raw)
assert (magic, version) == (b'glTF', 2)
size, = struct.unpack_from('<I', raw, 12)
model = json.loads(raw[20:20+size])
data = bytearray(raw[28+size:])
skin_names = ('ElderTorso', 'ElderThighL', 'ElderShinL', 'ElderFootL',
              'ElderThighR', 'ElderShinR', 'ElderFootR')
assert 'skins' not in model
primitive = model['meshes'][0]['primitives'][0]
mesh = model['nodes'][0]
assert mesh['rotation'][0] > .7 and mesh['rotation'][3] > .7

def smooth(a, b, x):
    t = min(1, max(0, (x-a)/(b-a)))
    return t*t*(3-2*t)

def accessor(payload, count, kind, component, target=None):
    data.extend(bytes(-len(data)%4))
    view = dict(buffer=0, byteOffset=len(data), byteLength=len(payload))
    if target:
        view['target'] = target
    data.extend(payload)
    model['bufferViews'].append(view)
    model['accessors'].append(dict(bufferView=len(model['bufferViews'])-1,
                                   componentType=component, count=count, type=kind))
    return len(model['accessors'])-1

def attribute(name):
    a = model['accessors'][primitive['attributes'][name]]
    view = model['bufferViews'][a['bufferView']]
    return view.get('byteOffset', 0)+a.get('byteOffset', 0), a

# Bake the existing +90° X orientation without changing the visible shape or UVs.
for name in ('POSITION', 'NORMAL'):
    start, a = attribute(name)
    for i in range(a['count']):
        offset = start+i*12
        x,y,z = struct.unpack_from('<fff', data, offset)
        struct.pack_into('<fff', data, offset, x,-z,y)
    if 'min' in a:
        x,y,z = a['min']
        X,Y,Z = a['max']
        a['min'],a['max'] = [x,-Z,y],[X,-z,Y]
mesh.pop('rotation')
mesh['skin'] = 0
positions, a = attribute('POSITION')
count = a['count']
joint_data, weight_data = bytearray(), bytearray()
for i in range(count):
    x,y,z = struct.unpack_from('<fff', data, positions+i*12)
    # Shoes are separate below the hem. Keep them rigid and weight the robe
    # gradually into the two legs, with the upper body held by the torso.
    if y < .067:
        weights = [(3 if x < 0 else 6,1)]
    else:
        body = smooth(.10,.47,y)
        foot = 1-smooth(.064,.16,y)
        thigh = smooth(.17,.31,y)
        left = 1-smooth(-.07,.07,x)
        weights = [(0,body)]
        for start,side in [(1,left),(4,1-left)]:
            total=(1-body)*side
            weights.extend([(start,total*(1-foot)*thigh),
                            (start+1,total*(1-foot)*(1-thigh)),
                            (start+2,total*foot)])
    best = sorted(weights,key=lambda pair:pair[1],reverse=True)[:4]
    best += [(0,0)]*(4-len(best))
    total = sum(w for _,w in best)
    joint_data.extend(bytes(j for j,_ in best))
    weight_data.extend(struct.pack('<4f',*(w/total for _,w in best)))

primitive['attributes']['JOINTS_0'] = accessor(joint_data,count,'VEC4',5121,34962)
primitive['attributes']['WEIGHTS_0'] = accessor(weight_data,count,'VEC4',5126,34962)
rest = [(0,0,0),(-.092,.49,-.025),(-.092,.275,-.025),(-.092,.052,-.025),
        (.109,.49,-.025),(.109,.275,-.025),(.109,.052,-.025)]
parents = [None,0,1,2,0,4,5]
nodes=model['nodes']
first=len(nodes)
inverse=bytearray()
for i,(name,point,parent) in enumerate(zip(skin_names,rest,parents)):
    origin=rest[parent] if parent is not None else (0,0,0)
    node=dict(name=name,translation=[v-p for v,p in zip(point,origin)])
    children=[first+k for k,p in enumerate(parents) if p==i]
    if children:
        node['children']=children
    nodes.append(node)
    x,y,z=point
    inverse.extend(struct.pack('<16f',1,0,0,0,0,1,0,0,0,0,1,0,-x,-y,-z,1))
model['scenes'][model.get('scene',0)]['nodes'].append(first)
model['skins']=[dict(name='ElderLowerBody',skeleton=first,
                     joints=list(range(first,first+len(rest))),
                     inverseBindMatrices=accessor(inverse,len(rest),'MAT4',5126))]
data.extend(bytes(-len(data)%4))
model['buffers'][0]['byteLength']=len(data)
header=json.dumps(model,separators=(',',':')).encode()
header+=b' '*(-len(header)%4)
target.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(header)+len(data),len(header),0x4e4f534a)
                   +header+struct.pack('<II',len(data),0x004e4942)+data)
