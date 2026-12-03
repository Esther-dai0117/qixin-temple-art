"""Build the two reference-based stylized lay characters and their walking rigs."""
import bpy
from mathutils import Vector
from math import cos, sin, tau
from pathlib import Path
import json
import struct

NAMES = ('ElderTorso','ElderThighL','ElderShinL','ElderFootL',
         'ElderThighR','ElderShinR','ElderFootR')
PARENTS = (None,0,1,2,0,4,5)


class Character:
    def __init__(self, female):
        self.vertices, self.faces, self.colors = [], [], []
        self.materials = []
        self.female = female
        self.cloth = self.material('襦衣','#a58778' if female else '#747789')
        self.trim = self.material('襟袖','#876c60' if female else '#626475')
        self.lower = self.material('裙裳' if female else '長褲','#91776a' if female else '#656a7b')
        self.skin = self.material('膚色','#d9a88c' if female else '#cb987a')
        self.bare_shadow = self.material('紅潤','#b37a69')
        self.hair = self.material('髮色','#352c28')
        self.hair_light = self.material('髮絲','#51423a')
        self.shoe = self.material('布鞋','#47413b')
        self.sole = self.material('鞋底','#847360')
        self.ivory = self.material('內領','#dfcbb2')
        self.eye = self.material('眼白','#e3cec2')
        self.iris = self.material('瞳仁','#443125')
        self.lip = self.material('唇色','#a86055' if female else '#9b6355')

    def material(self,name,color):
        m=bpy.data.materials.new(name)
        rgb=tuple((int(color[j:j+2],16)/255)**2.2 for j in (1,3,5))
        m.diffuse_color=(*rgb,1)
        m.use_nodes=True
        node=m.node_tree.nodes.get('Principled BSDF')
        node.inputs['Base Color'].default_value=(*rgb,1)
        node.inputs['Roughness'].default_value=.73
        self.materials.append(m)
        return len(self.materials)-1

    def rings(self,rings,color):
        sides=len(rings[0])
        start=len(self.vertices)
        self.vertices.extend(point for ring in rings for point in ring)
        faces=[tuple(start+i for i in reversed(range(sides)))]
        for row in range(len(rings)-1):
            for i in range(sides):
                a=start+row*sides+i
                b=start+row*sides+(i+1)%sides
                faces.append((a,b,b+sides,a+sides))
        i=start+(len(rings)-1)*sides
        faces.append(tuple(i+j for j in range(sides)))
        self.faces.extend(faces)
        self.colors.extend([color]*len(faces))

    def loft(self,levels,color,folds=0,sides=24):
        rings=[]
        for x,y,z,rx,ry in levels:
            row=[]
            for i in range(sides):
                a=i*tau/sides
                wrinkle=1+folds*(.68*cos(a*8)+.32*sin(a*13+z*8))
                row.append((x+rx*cos(a)*wrinkle,y+ry*sin(a)*wrinkle,z))
            rings.append(row)
        self.rings(rings,color)

    def tube(self,points,color,sides=12):
        rings=[]
        for i,(point,r1,r2) in enumerate(points):
            center=Vector(point)
            axis=(Vector(points[min(i+1,len(points)-1)][0])-Vector(points[max(0,i-1)][0])).normalized()
            u=axis.cross(Vector((0,1,0))).normalized()
            v=axis.cross(u)
            rings.append([center+r1*cos(j*tau/sides)*u+r2*sin(j*tau/sides)*v for j in range(sides)])
        self.rings(rings,color)

    def form(self, center, size, color,sides=22):
        x,y,z=center
        rx,ry,rz=size
        rings=[]
        for latitude in (-1.56,-1.23,-.90,-.58,-.27,0,.27,.58,.9,1.23,1.56):
            width=cos(latitude)
            rings.append([(x+rx*width*cos(j*tau/sides),y+ry*width*sin(j*tau/sides),z+rz*sin(latitude))
                          for j in range(sides)])
        self.rings(rings,color)

    def collar(self,points,width,color):
        """Round off the piping strip so it has a physical edge in side views."""
        tubes=[(p,width*.50,.009) for p in points]
        self.tube(tubes,color,9)

    def shoe_pair(self, x):
        self.loft([(x,-.041,.003,.041,.103),(x,-.041,.014,.049,.111),
                   (x,-.041,.022,.048,.109)],self.sole,sides=28)
        self.loft([(x,-.041,.020,.047,.108),(x,-.034,.043,.046,.101),
                   (x,-.006,.077,.040,.070),(x,.003,.088,.032,.047)],self.shoe,sides=28)

    def build(self, pose='walk'):
        female=self.female
        half=.171 if female else .192
        self.loft([(0,0,.685,half*.96,.123),(0,0,.75,half*.96,.118),
                   (0,.004,.895,half*.83,.107),(0,.009,1.07,half*.86,.121),
                   (0,.012,1.235,half,.11),(0,.015,1.31,half*.72,.086),
                   (0,.012,1.353,.058,.062)],self.cloth,.041,36)
        self.loft([(0,0,.68,half*.964,.127),(0,0,.698,half*.971,.126)],self.trim,.04,36)
        self.form((0,.011,1.348),(.043,.044,.073),self.skin)
        self.collar([(-.052,-.043,1.366),(0,-.082,1.255),(.054,-.045,1.365)],.050,self.ivory)
        self.collar([(.055,-.051,1.365),(.034,-.100,1.287),(-.021,-.120,1.177),
            (-.086,-.117,1.100),(-.104,-.104,.995)],.055,self.trim)
        self.collar([(-.055,-.049,1.363),(-.035,-.092,1.300),(.005,-.11,1.22)],.035,self.trim)
        for z in (1.07,.998,.922):
            self.form((-.075,-.111,z),(.029,.012,.009),self.trim,12)
            self.form((-.076,-.121,z+.001),(.011,.010,.011),self.cloth,12)
        if pose in ('kneel','sit'):
            offset = .55 if pose=='kneel' else .58
            self.make_head()
            self.vertices = [(x,y,z-offset) for x,y,z in self.vertices]
            self.seated_legs(pose)
        elif female:
            self.loft([(0,0,.123,.208,.139),(0,0,.17,.212,.138),
                       (0,.01,.32,.195,.128),(0,.01,.53,.173,.121),(0,.01,.73,.144,.107)],
                       self.lower,.065,42)
        for side in (-1,1):
            x=side*(.082 if female else .095)
            if pose not in ('kneel','sit') and not female:
                self.loft([(x,0,.095,.060,.059),(x,.01,.142,.071,.062),(x,.01,.265,.078,.067),
                           (x,.01,.44,.086,.078),(x,.007,.66,.098,.092),(x,.0,.78,.088,.087)],
                           self.lower,.053)
            elif pose not in ('kneel','sit'):
                self.loft([(x,0,.077,.031,.037),(x,0,.14,.033,.039),(x,.007,.70,.04,.044)],self.lower)
            if pose not in ('kneel','sit'):
                self.shoe_pair(x)
            shoulder=side*half
            if pose != 'walk':
                self.ritual_arm(side,shoulder,pose)
                continue
            # Lower the arms in the walking pose, retaining the references' wide cuffs.
            self.tube([((shoulder-side*.052,.010,1.262),.045,.061),
                       ((shoulder+side*.015,.007,1.220),.072,.074),
                       ((shoulder+side*.053,.006,1.145),.080,.076),
                       ((shoulder+side*.078,-.017,1.036),.078,.072),
                       ((shoulder+side*.069,-.064,.933),.070,.061),
                       ((shoulder+side*.053,-.096,.877),.064,.054)],self.cloth,18)
            self.tube([((shoulder+side*.055,-.093,.884),.065,.056),
                       ((shoulder+side*.052,-.100,.870),.064,.054)],self.trim,18)
            hand=shoulder+side*.045
            self.form((hand,-.102,.844),(.027,.021,.047),self.skin,16)
            for finger in range(4):
                self.form((hand+(finger-1.5)*.010,-.117,.820-.004*(finger in (1,2))),
                          (.0065,.008,.021),self.skin,10)
            self.form((hand-side*.026,-.116,.844),(.008,.010,.024),self.skin,11)
        if pose not in ('kneel','sit'):
            self.make_head()

    def seated_legs(self, pose):
        if pose == 'kneel':
            for side in (-1,1):
                x=side*.095
                self.tube([((x,.02,.235),.092,.091),((x,-.17,.121),.086,.077),
                           ((x,-.22,.070),.074,.067),((x,-.083,.060),.057,.053),
                           ((x,.12,.038),.038,.033)],self.lower,22)
                self.form((x,.18,.037),(.043,.073,.033),self.shoe)
            if self.female:
                self.form((0,-.062,.126),(.203,.235,.113),self.lower,34)
            return
        for side in (-1,1):
            y=-.180 if side == 1 else -.218
            self.tube([((side*.095,.015,.175),.106,.087),
                       ((side*.236,-.123,.112),.096,.085),
                       ((side*.220,-.201,.091),.085,.077),
                       ((side*.06,y,.078),.064,.065),
                       ((-side*.117,y,.071),.043,.056)],self.lower,26)
            self.form((-side*.136,y,.075),(.061,.048,.039),self.shoe)
        if self.female:
            self.loft([(0,-.044,.027,.232,.185),(0,-.041,.073,.300,.221),
                       (0,-.042,.123,.291,.204),(0,-.021,.181,.193,.153),
                       (0,0,.220,.137,.105)],self.lower,.064,42)

    def ritual_arm(self, side, shoulder, pose):
        offset = {'kneel': .55,'sit': .58,'palms': 0}[pose]
        cuff = (side*(.123 if pose=='sit' else .044),-.207 if pose=='sit' else -.222,
                .263 if pose=='sit' else .965-offset)
        elbow = (shoulder+side*.070,-.023,.985-offset)
        self.tube([((shoulder-side*.079,.007,1.221-offset),.055,.068),
                   ((shoulder-side*.016,.006,1.206-offset),.067,.067),
                   ((shoulder+side*.045,-.004,1.105-offset),.073,.077),
                   (elbow,.071,.069),
                   (((elbow[0]+cuff[0])*.5,(elbow[1]+cuff[1])*.5,(elbow[2]+cuff[2])*.5),.056,.053),
                   (cuff,.048,.048)],self.cloth,24)
        self.form(cuff,(.051,.048,.053),self.trim,24)
        if pose=='sit':
            # The visitor's own left hand rests above the right. Only thumbs and
            # index fingers project beyond the overlapped palms.
            self.form((side*.061,-.222,.253+side*.013),(.070,.032,.017),self.skin)
            self.form((side*.015,-.256,.253+side*.013),(.046,.010,.009),self.skin,16)
            self.tube([((side*.085,-.221,.258+side*.013),.009,.010),
                       ((side*.039,-.211,.281),.009,.010),
                       ((side*.005,-.216,.290),.008,.008)],self.skin,14)
            return
        self.form((side*.013,-.240,1.010-offset),(.014,.035,.050),self.skin)
        for finger in range(4):
            self.form((side*.009,-.267+finger*.014,1.064-offset-abs(finger-1)*.008),
                      (.0085,.0075,.039),self.skin,12)
        self.form((side*.011,-.203,1.027-offset),(.012,.013,.029),self.skin,16)

    def make_head(self):
        f=self.female
        self.loft([(0,-.006,1.386,.035,.036),(0,-.010,1.412,.049,.049),
                   (0,-.005,1.452,.066,.060),(0,0,1.494,.076 if f else .080,.068),
                   (0,.005,1.545,.074 if f else .079,.068),
                   (0,.010,1.588,.061,.059),(0,.012,1.611,.025,.029)],self.skin,.011,42)
        for k in (-1,1):
            self.form((k*.073,.004,1.475),(.016,.021,.032),self.skin)
            self.form((k*.081,-.004,1.477),(.006,.016,.021),self.bare_shadow,12)
            x=k*.032
            z=1.512 if f else 1.508
            self.form((x,-.058,z),(.0165,.011,.0092),self.eye,18)
            self.form((x,-.0685,z),(.0062,.0035,.0068),self.iris,16)
            self.form((x-.001,-.0716,z+.002),(.0021,.0015,.0020),self.eye,10)
            self.tube([((x-.016,-.064,z+.000),.0016,.0021),
                       ((x,-.069,z+.009),.0024,.0023),
                       ((x+.016,-.064,z+.001),.0014,.0014)],self.hair,8)
            self.tube([((x-.018,-.062,z+.020),.0019,.0030),
                       ((x,-.068,z+.025),.0029,.0040),
                       ((x+.016,-.063,z+.019),.0014,.0021)],self.hair,9)
        self.form((0,-.066,1.483),(.009,.015,.026),self.skin,18)
        self.form((0,-.079,1.47),(.013,.011,.010),self.skin,18)
        self.tube([((-.023,-.058,1.441),.0019,.0029),
                   ((-.009,-.065,1.438),.0032,.0040),
                   ((.009,-.065,1.438),.0032,.0040),
                   ((.023,-.058,1.441),.0019,.0029)],self.lip,10)
        self.form((0,.024,1.587),(.081,.078,.065),self.hair,28)
        for side in (-1,1):
            self.form((side*.065,.018,1.554),(.022,.054,.052),self.hair)
            self.tube([((side*.037,-.015,1.618),.007,.009),
                       ((side*.067,-.027,1.590),.013,.010),
                       ((side*.071,-.029,1.555),.007,.009)],self.hair_light)
        if f:
            self.form((0,.085,1.54),(.071,.049,.052),self.hair)
            self.form((0,.108,1.545),(.046,.036,.038),self.hair_light)
        else:
            for i in range(8):
                x=(i-3.5)*.016
                self.tube([((x,-.043,1.582+abs(x)*.17),.011,.012),
                           ((x+.006,-.046,1.613+cos(i)*.010),.015,.012),
                           ((x+.014,-.023,1.632-abs(x)*.10),.014,.011),
                           ((x+.016,.024,1.638-abs(x)*.21),.003,.005)],
                          self.hair_light if i%3==0 else self.hair,11)

    def object(self,name):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices,[],self.faces)
        for m in self.materials:
            mesh.materials.append(m)
        for face,color in zip(mesh.polygons,self.colors):
            face.material_index=color
            face.use_smooth=True
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(obj)


def rig(path, female):
    """Use glTF translate-only bind joints for compatibility with the shared gait solver."""
    raw=path.read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    model=json.loads(raw[20:20+size])
    data=bytearray(raw[28+size:])

    def accessor(payload,count,kind,component,target=None):
        data.extend(bytes(-len(data)%4))
        view=dict(buffer=0,byteOffset=len(data),byteLength=len(payload))
        if target:
            view['target']=target
        data.extend(payload)
        model['bufferViews'].append(view)
        model['accessors'].append(dict(bufferView=len(model['bufferViews'])-1,
                                       componentType=component,count=count,type=kind))
        return len(model['accessors'])-1

    def smooth(lo,hi,value):
        t=min(1,max(0,(value-lo)/(hi-lo)))
        return t*t*(3-2*t)

    for primitive in model['meshes'][0]['primitives']:
        material_name=model['materials'][primitive['material']]['name']
        p=model['accessors'][primitive['attributes']['POSITION']]
        view=model['bufferViews'][p['bufferView']]
        offset=view.get('byteOffset',0)+p.get('byteOffset',0)
        stride=view.get('byteStride',12)
        joints,weights=bytearray(),bytearray()
        for i in range(p['count']):
            x,y,z=struct.unpack_from('<fff',data,offset+i*stride)
            side=1 if x<0 else 4
            if material_name in ('布鞋','鞋底') or y<.077:
                pairs=[(side+2,1.)]
            elif y>=.77:
                pairs=[(0,1.)]
            else:
                torso=smooth(.61,.77,y)
                thigh=smooth(.34,.54,y)
                foot=1-smooth(.075,.17,y)
                if female and y>=.118:
                    right=smooth(-.09,.09,x)
                    pairs=[(0,torso)]
                    for leg,weight in ((1,1-right),(4,right)):
                        value=(1-torso)*weight
                        pairs.extend(((leg,value*(1-foot)*thigh),
                                      (leg+1,value*(1-foot)*(1-thigh)),
                                      (leg+2,value*foot)))
                    pairs=sorted(pairs,key=lambda pair:pair[1],reverse=True)[:4]
                    total=sum(w for _,w in pairs)
                    pairs=[(j,w/total) for j,w in pairs]
                else:
                    pairs=[(0,torso),(side,(1-torso)*(1-foot)*thigh),
                           (side+1,(1-torso)*(1-foot)*(1-thigh)),(side+2,(1-torso)*foot)]
            pairs.extend([(0,0.)]*(4-len(pairs)))
            joints.extend(j for j,w in pairs)
            weights.extend(struct.pack('<4f',*(w for j,w in pairs)))
        primitive['attributes']['JOINTS_0']=accessor(joints,p['count'],'VEC4',5121,34962)
        primitive['attributes']['WEIGHTS_0']=accessor(weights,p['count'],'VEC4',5126,34962)
    nodes=model['nodes']
    assert len(nodes)==1 and 'rotation' not in nodes[0] and 'translation' not in nodes[0]
    nodes[0]['skin']=0
    first=len(nodes)
    w=.082 if female else .095
    rest=[(0,0,0)]
    for x in (-w,w):
        rest.extend(((x,.766,0),(x,.432,0),(x,.065,0)))
    inverse=bytearray()
    for i,(name,point,parent) in enumerate(zip(NAMES,rest,PARENTS)):
        origin=rest[parent] if parent is not None else (0,0,0)
        node=dict(name=name,translation=[v-o for v,o in zip(point,origin)])
        children=[first+k for k,p in enumerate(PARENTS) if p==i]
        if children:
            node['children']=children
        nodes.append(node)
        x,y,z=point
        inverse.extend(struct.pack('<16f',1,0,0,0,0,1,0,0,0,0,1,0,-x,-y,-z,1))
    model['scenes'][model.get('scene',0)]['nodes'].append(first)
    model['skins']=[dict(name='LaypersonRig',skeleton=first,joints=list(range(first,first+len(rest))),
                         inverseBindMatrices=accessor(inverse,len(rest),'MAT4',5126))]
    data.extend(bytes(-len(data)%4))
    model['buffers'][0]['byteLength']=len(data)
    head=json.dumps(model,separators=(',',':')).encode()
    head+=b' '*(-len(head)%4)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(head)+len(data))
                     +struct.pack('<II',len(head),0x4e4f534a)+head
                     +struct.pack('<II',len(data),0x004e4942)+data)


if __name__ == '__main__':
    dest=Path(__file__).resolve().parents[1]/'characters'/'laypeople'/'3d'
    dest.mkdir(parents=True,exist_ok=True)
    for character,female in (('man',False),('woman',True)):
        for pose in ('walk','palms','kneel','sit'):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            figure=Character(female)
            figure.build(pose)
            figure.object('Laywoman' if female else 'Layman')
            suffix = '' if pose == 'walk' else '-'+pose
            path=dest/(character+suffix+'.glb')
            bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB')
            if pose == 'walk':
                rig(path,female)
