# -*- coding: utf-8 -*-
"""
棲心聖境 · 國風寺院 3D 建模腳本（Blender bpy，可後台運行）

用途：按「中軸對稱」構圖（參考 maps/guofeng-aerial-aligned-gate.png）程序化建模，
      產出國風動漫風格的寺院建築群 —— 地形（依山遞高）＋ 中軸對稱建築
      （山門 → 放生池/鐘鼓樓 → 大雄寶殿重檐歇山+斗拱 → 後方殿宇層層遞高）。

運行方式（任一裝有 Blender 3.x/4.x/5.x 的機器）：
    blender --background --python build-temple.py
    blender -b --python build-temple.py

產出（默認寫到腳本同級 ../out_temple/）：
    temple.glb            —— 單文件 GLB（含材質），供 Three.js 加載
    temple.blend          —— 可繼續編輯的工程
    render_front.png / render_three_quarter.png / render_aerial.png —— 三張效果圖

依賴：僅 Blender 內建，無外部包、無插件、無 MCP。
寫法遵循 Blender 5.x 官方最佳實踐：數據 API 優先、bpy.ops 用 temp_override 包裹、
        材質節點按 node.type=='BSDF_PRINCIPLED' 查找、引擎枚舉自動兼容（EEVEE/CYCLES）。
"""

import bpy
import bmesh
import math
import os
import random
from mathutils import Vector

# ============================================================
# 0. 通用工具（源自 blender-arch-viz script-cookbook，經真機驗證）
# ============================================================

def begin():
    try:
        bpy.ops.object.mode_set(mode='OBJECT')
    except Exception:
        pass
    for o in list(bpy.context.selected_objects):
        o.select_set(False)

def wipe():
    begin()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)

def col(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

def to_col(obj, name):
    c = col(name)
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    c.objects.link(obj)
    return obj

def hx(s, gamma=True):
    s = s.lstrip('#')
    v = tuple(int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return tuple(c ** 2.2 for c in v) if gamma else v

def rgb(color):
    if isinstance(color, str):
        return hx(color)
    c = tuple(color)
    if len(c) == 4:
        c = c[:3]
    return c

def mat(name, color, rough=0.6, metal=0.0, trans=0.0, emit=None, emit_strength=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None:
        return m
    def setv(keys, v):
        for k in keys:
            if k in b.inputs:
                b.inputs[k].default_value = v
                return
    color = rgb(color)
    setv(['Base Color'], (*color, 1.0))
    setv(['Roughness'], rough)
    setv(['Metallic'], metal)
    setv(['Transmission Weight', 'Transmission'], trans)
    if emit is not None:
        setv(['Emission Color', 'Emission'], (*rgb(emit), 1.0))
        setv(['Emission Strength'], emit_strength)
    m.diffuse_color = (*color, 1.0)
    return m

def box(name, dims, loc=(0, 0, 0), rot=(0, 0, 0), material=None, col_name=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(dims), verts=bm.verts)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc; ob.rotation_euler = rot
    bpy.context.scene.collection.objects.link(ob)
    if col_name: to_col(ob, col_name)
    if material: ob.data.materials.append(material)
    return ob

def cyl(name, r, h, loc=(0, 0, 0), seg=24, material=None, col_name=None, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    try:
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                              radius1=r, radius2=r, depth=h)
    except TypeError:
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                              diameter1=r * 2, diameter2=r * 2, depth=h)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc; ob.rotation_euler = rot
    bpy.context.scene.collection.objects.link(ob)
    if col_name: to_col(ob, col_name)
    if material: ob.data.materials.append(material)
    return ob

def cone(name, r1, r2, h, loc=(0, 0, 0), seg=24, material=None, col_name=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                          radius1=r1, radius2=r2, depth=h)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    bpy.context.scene.collection.objects.link(ob)
    if col_name: to_col(ob, col_name)
    if material: ob.data.materials.append(material)
    return ob

def apply_scale(ob):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    with bpy.context.temp_override(active_object=ob, selected_objects=[ob]):
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.select_set(False)

def aim(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

def cam(name, loc, target, lens=35):
    cd = bpy.data.cameras.new(name)
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    aim(ob, target)
    cd.lens = lens
    bpy.context.scene.camera = ob
    return ob

def sun(name, rot_deg=(55, 0, 135), power=3.0, angle=0.03, color=(1, 0.96, 0.9)):
    ld = bpy.data.lights.new(name, 'SUN')
    ld.energy = power; ld.angle = angle; ld.color = rgb(color)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = [math.radians(a) for a in rot_deg]
    return ob

def sky(sun_elevation=35.0, sun_rotation=135.0, strength=1.0):
    w = bpy.context.scene.world or bpy.data.worlds.new('World')
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    tex = nt.nodes.new('ShaderNodeTexSky')
    try:
        opts = [e.identifier for e in tex.bl_rna.properties['sky_type'].enum_items]
    except Exception:
        opts = []
    for want in ('NISHITA', 'HOSEK_WILKIE', 'PREETHAM'):
        if want in opts:
            tex.sky_type = want
            break
    for k, v in (('sun_elevation', sun_elevation), ('sun_rotation', sun_rotation), ('turbidity', 3.0)):
        if hasattr(tex, k):
            setattr(tex, k, v)
    bg.inputs['Strength'].default_value = strength
    nt.links.new(tex.outputs['Color'], bg.inputs['Color'])
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    return w

def set_engine(realtime=True):
    r = bpy.context.scene.render
    for e in (('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT') if realtime else ('CYCLES',)):
        try:
            r.engine = e
            return e
        except TypeError:
            continue
    return r.engine

def bbox():
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c)
           for o in bpy.context.scene.objects if o.type == 'MESH'
           for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx

# ============================================================
# 1. 國風材質
# ============================================================
M_ROOF   = None   # 深灰瓦
M_RIDGE  = None   # 金色正脊
M_PILLAR = None   # 朱紅柱
M_WALL   = None   # 黃牆
M_STONE  = None   # 白石台基/石欄
M_WATER  = None   # 池水
M_WOOD   = None   # 木構斗拱（深赭）

def make_materials():
    global M_ROOF, M_RIDGE, M_PILLAR, M_WALL, M_STONE, M_WATER, M_WOOD
    M_ROOF   = mat('M_roof',   '#4a4a52', rough=0.85)
    M_RIDGE  = mat('M_ridge',  '#c9a34a', rough=0.55, metal=0.1)
    M_PILLAR = mat('M_pillar', '#b23a2e', rough=0.7)
    M_WALL   = mat('M_wall',   '#e0c878', rough=0.9)
    M_STONE  = mat('M_stone',  '#cfc8ba', rough=0.9)
    M_WATER  = mat('M_water',  '#4a8f86', rough=0.15, metal=0.15)
    M_WOOD   = mat('M_wood',   '#6a4a32', rough=0.8)

# ============================================================
# 2. 歇山式屋頂（含飛檐上翹與斗拱）
#    —— 國風建築核心構件
# ============================================================
def xieshan_roof(name, w, d, h_eave, h_ridge, overhang=0.6, eave_up=0.35,
                 loc=(0, 0, 0), col_name='屋頂', ridge_mat=None, roof_mat=None):
    """
    歇山頂：正脊 + 四坡 + 飛檐上翹（四角/兩端檐口向上勾起）。
    w = X 向面寬，d = Y 向進深；h_eave 檐口高，h_ridge 正脊高。
    loc 為屋頂底部中心（已含檐口高度基線）。
    """
    roof_mat = roof_mat or M_ROOF
    ridge_mat = ridge_mat or M_RIDGE
    W = w + 2 * overhang
    D = d + 2 * overhang
    hr = h_ridge - h_eave

    # 用四坡頂近似歇山：前後坡 + 左右側坡
    hw, hd = W / 2, D / 2
    verts = [
        (-hw, -hd, 0), (hw, -hd, 0), (hw, 0, hr), (-hw, 0, hr),   # 前坡
        (hw, hd, 0), (-hw, hd, 0),                                  # 後坡
    ]
    # 前坡(0-3) 後坡(4-5 + 2,3) 兩端山花
    faces = [
        (0, 1, 2, 3),        # 前坡
        (5, 4, 2, 3),        # 後坡
        (1, 4, 2), (0, 3, 5),  # 兩端（歇山山花，簡化為三角）
    ]
    me = bpy.data.meshes.new(name + '_roof')
    me.from_pydata(verts, [], faces)
    me.validate(); me.update()
    ob = bpy.data.objects.new(name + '_roof', me)
    ob.location = (loc[0], loc[1], loc[2] + h_eave)
    bpy.context.scene.collection.objects.link(ob)
    to_col(ob, col_name)
    ob.data.materials.append(roof_mat)

    # 正脊（金色，中央一條）
    ridge = box(name + '_ridge', (W * 0.9, 0.22, 0.28),
                (loc[0], loc[1], loc[2] + h_ridge), (0, 0, 0), ridge_mat, col_name)

    # 飛檐上翹：四個檐角各一個向上勾起的小翹角（錐形，略旋轉）
    for sx in (-1, 1):
        for sy in (-1, 1):
            tip = cone(name + f'_eave_{sx}_{sy}', 0.18, 0.05, eave_up * 2.2,
                       (loc[0] + sx * hw * 0.92, loc[1] + sy * hd * 0.92,
                        loc[2] + h_eave + eave_up * 0.5),
                       8, roof_mat, col_name)
            tip.rotation_euler = (sx * 0.7, sy * 0.7, 0)
    return ob

def dougong(name, loc, scale=1.0, col_name='斗拱', wood_mat=None):
    """
    轉角斗拱：坐斗 + 兩層拱（十字交疊）+ 小升，國風屋簷下最醒目的木構。
    """
    wood_mat = wood_mat or M_WOOD
    g = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(g)
    g.location = loc
    to_col(g, col_name)

    # 坐斗（下方大方塊）
    box(name + '_zuo', (0.28, 0.28, 0.24) if False else (0.28, 0.28, 0.20),
        (0, 0, 0.10), (0, 0, 0), wood_mat, col_name)
    # 兩層拱：X 向拱 + Y 向拱（十字）
    box(name + '_gong1', (0.6, 0.14, 0.14), (0, 0, 0.30), (0, 0, 0), wood_mat, col_name)
    box(name + '_gong2', (0.14, 0.6, 0.14), (0, 0, 0.30), (0, 0, 0), wood_mat, col_name)
    # 上層小升
    box(name + '_sheng', (0.20, 0.20, 0.12), (0, 0, 0.44), (0, 0, 0), wood_mat, col_name)
    g.scale = (scale, scale, scale)
    return g

# ============================================================
# 3. 殿宇（台基 + 牆體 + 朱柱 + 歇山頂 + 斗拱）
# ============================================================
def build_hall(name, w, d, h_wall, h_eave, h_ridge, loc, col_name='殿堂',
               double_roof=False, n_cols=3):
    """
    一座歇山殿宇。loc = 台基底面中心（z=地面標高）。
    double_roof=True 做重檐（主殿用）。
    """
    g = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(g)
    g.location = loc
    to_col(g, col_name)

    z = 0.0
    # 台基
    box(name + '_base', (w + 0.8, d + 0.8, 0.6), (0, 0, 0.3), (0, 0, 0), M_STONE, col_name)
    z = 0.6
    # 牆體（黃牆）
    box(name + '_wall', (w, d, h_wall), (0, 0, z + h_wall / 2), (0, 0, 0), M_WALL, col_name)
    # 正面朱柱（沿 X 向排列，貼前牆）
    for i in range(n_cols):
        x = -w / 2 + w * (i + 0.5) / n_cols
        cyl(name + f'_col{i}', 0.14, h_wall, (x, d / 2 + 0.04, z + h_wall / 2),
            16, M_PILLAR, col_name)
    # 屋頂
    roof_h_eave = z + h_wall
    if double_roof:
        # 下層檐（較寬、較矮）
        xieshan_roof(name, w + 0.8, d + 0.8, roof_h_eave, roof_h_eave + 0.7,
                     loc=(0, 0, 0), col_name=col_name)
        # 上層檐（較窄、較高，重檐）
        xieshan_roof(name + '_upper', w * 0.66, d * 0.66,
                     roof_h_eave + 0.7, roof_h_eave + h_ridge, overhang=0.4,
                     loc=(0, 0, 0), col_name=col_name)
    else:
        xieshan_roof(name, w, d, roof_h_eave, roof_h_eave + h_ridge,
                     loc=(0, 0, 0), col_name=col_name)
    # 斗拱（轉角四處，屋簷下）
    for sx in (-1, 1):
        for sy in (-1, 1):
            dougong(name + f'_dg_{sx}_{sy}',
                    (sx * (w / 2 - 0.1), sy * (d / 2 - 0.1), roof_h_eave),
                    scale=0.9, col_name=col_name)
    return g

def build_pavilion(name, size, height, loc, col_name='亭樓'):
    """重檐亭（鐘樓/鼓樓用）：台基 + 立柱 + 下檐 + 攢尖頂。"""
    g = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(g)
    g.location = loc
    to_col(g, col_name)
    box(name + '_base', (size * 1.4, size * 1.4, 0.6), (0, 0, 0.3), (0, 0, 0), M_STONE, col_name)
    for i in range(4):
        a = (i / 4) * math.tau + math.pi / 4
        cyl(name + f'_col{i}', 0.12, height,
            (math.cos(a) * size * 0.42, math.sin(a) * size * 0.42, 0.6 + height / 2),
            12, M_PILLAR, col_name)
    # 下檐
    xieshan_roof(name + '_eave', size * 1.1, size * 1.1, 0.6 + height, 0.6 + height + 0.5,
                 overhang=0.3, eave_up=0.3, loc=(0, 0, 0), col_name=col_name)
    # 攢尖頂（上層圓錐）
    cone(name + '_top', size * 0.55, 0.05, size * 0.8,
         (0, 0, 0.6 + height + 0.5 + size * 0.4), 12, M_ROOF, col_name)
    # 寶頂
    cyl(name + '_finial', 0.06, size * 0.3, (0, 0, 0.6 + height + 0.5 + size * 0.85), 8, M_RIDGE, col_name)
    return g

# ============================================================
# 4. 地形（依山遞高）
# ============================================================
def build_terrain(size_x=40, size_y=48, max_h=6.0):
    """起伏山勢地面：北側（後方）高、南側（山門）低，中軸兩側緩坡。"""
    sub = 64
    me = bpy.data.meshes.new('terrain')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=sub, y_segments=sub, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((size_x, size_y, 1.0)), verts=bm.verts)
    # 位移：依 Y（北高南低）+ 中軸隆起 + 隨機微起伏
    rnd = random.Random(7)
    for v in bm.verts:
        x = v.co.x
        y = v.co.y
        # 北高南低：y 越大（越北）越高
        slope = (y / size_y + 0.5) * max_h * 0.55
        # 中軸微隆起（建築落腳更穩）
        ridge = math.exp(-(x * x) / 60.0) * 1.2
        # 隨機起伏
        noise = rnd.uniform(0, 0.8)
        v.co.z = slope + ridge + noise
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('terrain', me)
    bpy.context.scene.collection.objects.link(ob)
    to_col(ob, '地形')
    m_ground = mat('M_ground', '#6a8f5a', rough=0.95)
    ob.data.materials.append(m_ground)
    return ob

# ============================================================
# 5. 放生池
# ============================================================
def build_pond(loc, r=4.0):
    g = bpy.data.objects.new('pond', None)
    bpy.context.scene.collection.objects.link(g)
    g.location = loc
    to_col(g, '水系')
    cyl('pond_water', r, 0.3, (0, 0, 0.15), 40, M_WATER, '水系')
    # 石欄一圈
    for i in range(20):
        a = (i / 20) * math.tau
        box(f'pond_rail{i}', (0.2, 0.2, 0.7),
            (math.cos(a) * (r + 0.4), math.sin(a) * (r + 0.4), 0.35),
            (0, 0, 0), M_STONE, '水系')
    return g

# ============================================================
# 6. 主場景
# ============================================================
def build_scene():
    wipe()
    make_materials()

    terrain = build_terrain()
    sky(strength=1.1)
    sun('sun', power=3.0)

    # 中軸對稱建築群（對稱軸 X=0，中軸沿 Y 由南向北 = -Y 到 +Y）
    AXIS = 0.0
    # 山門（南端）
    build_hall('gate', 6.0, 2.6, 2.2, 2.8, 4.0, (AXIS, -16.0, 0), col_name='建築')
    # 放生池（山門正北）
    build_pond((AXIS, -9.0, 0), r=4.0)
    # 鐘樓 / 鼓樓（放生池兩側對稱）
    build_pavilion('bell_tower', 2.2, 2.6, (5.2, -9.0, 0), col_name='建築')
    build_pavilion('drum_tower', 2.2, 2.6, (-5.2, -9.0, 0), col_name='建築')
    # 大雄寶殿（中軸核心，重檐）
    build_hall('main_hall', 9.0, 6.0, 3.2, 4.2, 6.0, (AXIS, -3.0, 0.4),
               col_name='建築', double_roof=True, n_cols=5)
    # 後方殿宇（依山遞高，兩座對稱配殿 + 中軸藏經閣）
    build_hall('west_hall', 5.0, 3.6, 2.4, 3.2, 4.6, (5.5, 3.0, 0.9), col_name='建築')
    build_hall('east_hall', 5.0, 3.6, 2.4, 3.2, 4.6, (-5.5, 3.0, 0.9), col_name='建築')
    build_hall('library', 6.0, 4.0, 2.8, 3.6, 5.2, (AXIS, 8.0, 1.4), col_name='建築')

    return terrain

# ============================================================
# 7. 渲染 + 導出
# ============================================================
def render_and_export(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    set_engine(realtime=True)
    try:
        sc.eevee.taa_render_samples = 64
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.image_settings.file_format = 'PNG'
    mn, mx = bbox()
    c = (mn + mx) / 2
    dist = (mx - mn).length / 2 * 1.6
    DIRS = {
        'front': (0, -1, 0.10),
        'three_quarter': (0.7, -0.7, 0.45),
        'aerial': (0.6, -0.6, 1.1),
    }
    outs = []
    for v, d in DIRS.items():
        dd = Vector(d).normalized()
        tmp = cam('_tmp_' + v, c + dd * dist, c, lens=38)
        p = os.path.join(out_dir, f'render_{v}.png')
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        outs.append(p)
        bpy.data.objects.remove(tmp, do_unlink=True)

    # 導出 GLB
    glb_path = os.path.join(out_dir, 'temple.glb')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB',
                              export_apply=True, use_selection=False)

    # 保存 .blend
    blend_path = os.path.join(out_dir, 'temple.blend')
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    return outs, glb_path, blend_path

# ============================================================
# 主入口
# ============================================================
if __name__ == '__main__':
    base = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(base, '..', 'out_temple')
    build_scene()
    outs, glb_path, blend_path = render_and_export(out_dir)
    print('[INFO] 渲染完成:')
    for p in outs:
        print('  ', p)
    print('[INFO] GLB:', glb_path)
    print('[INFO] BLEND:', blend_path)
