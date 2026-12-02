# -*- coding: utf-8 -*-
"""
棲心聖境 · 國風寺院 3D 建模腳本（Blender bpy，可後台運行）

用途：按「國清寺真實佈局」程序化建模 —— 五條南北縱軸、依山就勢層層遞高、
      山門朝東、不對稱（非中軸對稱）、彼此不平行不垂直、自然散落，
      產出國風動漫風格的寺院建築群。
      參考 maps/guoqing-layout-reference.jpg（浙江天台國清寺實景）。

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

# 零件坐標統一為「相對 parent 的局部坐標」；parent 傳入後，loc 即局部坐標。
def _link(ob, parent, loc, rot=(0, 0, 0)):
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    return ob

def box(name, dims, loc=(0, 0, 0), rot=(0, 0, 0), material=None, col_name=None, parent=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(dims), verts=bm.verts)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    _link(ob, parent, loc, rot)
    if col_name: to_col(ob, col_name)
    if material: ob.data.materials.append(material)
    return ob

def cyl(name, r, h, loc=(0, 0, 0), seg=24, material=None, col_name=None, rot=(0, 0, 0), parent=None):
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
    _link(ob, parent, loc, rot)
    if col_name: to_col(ob, col_name)
    if material: ob.data.materials.append(material)
    return ob

def cone(name, r1, r2, h, loc=(0, 0, 0), seg=24, material=None, col_name=None, parent=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                          radius1=r1, radius2=r2, depth=h)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    _link(ob, parent, loc, (0, 0, 0))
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
    """
    淡彩天空背景（國風動漫感）。
    不用 TexSky/Nishita 物理天空——在 Intel 核顯上 EEVEE_NEXT 渲染會極慢甚至卡死；
    改用純淡藍色背景，渲染快、背景不再是純黑。
    """
    w = bpy.context.scene.world or bpy.data.worlds.new('World')
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (0.30, 0.62, 0.90, 1.0)   # 明快天藍（國風淡彩，藍色更明確）
    bg.inputs['Strength'].default_value = 1.0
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
    M_ROOF   = mat('M_roof',   '#3f4750', rough=0.75)   # 深青灰瓦（更沉稳、有對比）
    M_RIDGE  = mat('M_ridge',  '#e6b84a', rough=0.45, metal=0.2)   # 明金正脊
    M_PILLAR = mat('M_pillar', '#d43a2a', rough=0.5)    # 鮮朱紅柱
    M_WALL   = mat('M_wall',   '#f0dfae', rough=0.85)   # 淡赭黃牆
    M_STONE  = mat('M_stone',  '#e8e4d8', rough=0.85)   # 白石台基
    M_WATER  = mat('M_water',  '#2f8f84', rough=0.1, metal=0.1)   # 青碧池水
    M_WOOD   = mat('M_wood',   '#8a5a34', rough=0.65)   # 木構斗拱（暖赭）

# ============================================================
# 2. 歇山式屋頂（含飛檐上翹與斗拱）
#    —— 國風建築核心構件
# ============================================================
def xieshan_roof(name, w, d, h_eave, h_ridge, overhang=0.6, eave_up=0.55,
                 loc=(0, 0, 0), col_name='屋頂', ridge_mat=None, roof_mat=None,
                 parent=None):
    """
    歇山頂：正脊 + 四坡 + 飛檐上翹（四角/兩端檐口向上勾起）。
    w = X 向面寬，d = Y 向進深；h_eave 檐口高，h_ridge 正脊高。
    loc 為屋頂底部中心（相對 parent 的局部坐標，已含檐口高度基線）。
    """
    roof_mat = roof_mat or M_ROOF
    ridge_mat = ridge_mat or M_RIDGE
    W = w + 2 * overhang
    D = d + 2 * overhang
    hr = h_ridge - h_eave

    hw, hd = W / 2, D / 2
    verts = [
        (-hw, -hd, 0), (hw, -hd, 0), (hw, 0, hr), (-hw, 0, hr),   # 前坡
        (hw, hd, 0), (-hw, hd, 0),                                  # 後坡
    ]
    faces = [
        (0, 1, 2, 3),        # 前坡
        (5, 4, 2, 3),        # 後坡
        (1, 4, 2), (0, 3, 5),  # 兩端（歇山山花，簡化為三角）
    ]
    me = bpy.data.meshes.new(name + '_roof')
    me.from_pydata(verts, [], faces)
    me.validate(); me.update()
    ob = bpy.data.objects.new(name + '_roof', me)
    _link(ob, parent, (loc[0], loc[1], loc[2] + h_eave))
    to_col(ob, col_name)
    ob.data.materials.append(roof_mat)

    # 正脊（金色，中央一條）
    ridge = box(name + '_ridge', (W * 0.9, 0.22, 0.28),
                (loc[0], loc[1], loc[2] + h_ridge), (0, 0, 0), ridge_mat, col_name, parent)

    # 飛檐上翹：四個檐角各做一條金色的「翹脊」——
    # 沿對角線方向、從檐口向斜上方高高翹起的長條，末端尖細上卷。
    # 金色與深灰瓦形成強烈對比，遠看也能一眼看出飛檐卷翹。
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * hw, sy * hd
            dgn = math.hypot(lx, ly)
            tip_len = eave_up * 3.0                  # 翹脊向外延伸長度
            tip_h = eave_up * 3.2                    # 翹脊末端上翹高度
            ang = math.atan2(ly, lx)
            # 翹脊主體：金色長條，從檐口斜向上翹起
            wing = box(name + f'_wing_{sx}_{sy}', (tip_len, 0.26, 0.22),
                       (loc[0] + lx * 0.80, loc[1] + ly * 0.80,
                        loc[2] + h_eave + tip_h * 0.5),
                       (0, 0, 0), ridge_mat, col_name, parent)
            pitch = tip_h / tip_len
            wing.rotation_euler = (sy * pitch, -sx * pitch, ang)
            # 末端金色錐尖，強化「檐角卷起」
            curl = cone(name + f'_curl_{sx}_{sy}', 0.16, 0.03, tip_h * 1.2,
                        (loc[0] + lx * 1.06, loc[1] + ly * 1.06,
                         loc[2] + h_eave + tip_h * 1.15),
                        8, ridge_mat, col_name, parent)
            curl.rotation_euler = (sy * 0.9, -sx * 0.9, 0)
    return ob

def dougong(name, loc, scale=1.0, col_name='斗拱', wood_mat=None, parent=None):
    """
    轉角斗拱：坐斗 + 兩層拱（十字交疊）+ 小升，國風屋簷下最醒目的木構。
    loc 為相對 parent 的局部坐標。
    """
    wood_mat = wood_mat or M_WOOD
    g = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(g)
    if parent is not None:
        g.parent = parent
    g.location = loc
    to_col(g, col_name)

    # 坐斗（下方大方塊）
    box(name + '_zuo', (0.28, 0.28, 0.20), (0, 0, 0.10), (0, 0, 0), wood_mat, col_name, g)
    # 兩層拱：X 向拱 + Y 向拱（十字）
    box(name + '_gong1', (0.6, 0.14, 0.14), (0, 0, 0.30), (0, 0, 0), wood_mat, col_name, g)
    box(name + '_gong2', (0.14, 0.6, 0.14), (0, 0, 0.30), (0, 0, 0), wood_mat, col_name, g)
    # 上層小升
    box(name + '_sheng', (0.20, 0.20, 0.12), (0, 0, 0.44), (0, 0, 0), wood_mat, col_name, g)
    g.scale = (scale, scale, scale)
    return g

# ============================================================
# 3. 殿宇（台基 + 牆體 + 朱柱 + 歇山頂 + 斗拱）
# ============================================================
def build_hall(name, w, d, h_wall, h_eave, h_ridge, loc, col_name='殿堂',
               double_roof=False, n_cols=3):
    """
    一座歇山殿宇。loc = 台基底面中心（z=地面標高，世界坐標）。
    所有零件 parent 到定位空物體 g，loc 決定建築世界位置。
    double_roof=True 做重檐（主殿用）。
    """
    g = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(g)
    g.location = loc
    to_col(g, col_name)

    z = 0.0
    # 台基
    box(name + '_base', (w + 0.8, d + 0.8, 0.6), (0, 0, 0.3), (0, 0, 0), M_STONE, col_name, g)
    z = 0.6
    # 牆體（黃牆）
    box(name + '_wall', (w, d, h_wall), (0, 0, z + h_wall / 2), (0, 0, 0), M_WALL, col_name, g)
    # 正面朱柱（沿 X 向排列，貼前牆，加粗外移更醒目）
    for i in range(n_cols):
        x = -w / 2 + w * (i + 0.5) / n_cols
        cyl(name + f'_col{i}', 0.18, h_wall, (x, d / 2 + 0.10, z + h_wall / 2),
            16, M_PILLAR, col_name, parent=g)
    # 屋頂
    roof_h_eave = z + h_wall
    if double_roof:
        xieshan_roof(name, w + 0.8, d + 0.8, roof_h_eave, roof_h_eave + 0.7,
                     loc=(0, 0, 0), col_name=col_name, parent=g)
        xieshan_roof(name + '_upper', w * 0.66, d * 0.66,
                     roof_h_eave + 0.7, roof_h_eave + h_ridge, overhang=0.4,
                     loc=(0, 0, 0), col_name=col_name, parent=g)
    else:
        xieshan_roof(name, w, d, roof_h_eave, roof_h_eave + h_ridge,
                     loc=(0, 0, 0), col_name=col_name, parent=g)
    # 斗拱（轉角四處，屋簷下）
    for sx in (-1, 1):
        for sy in (-1, 1):
            dougong(name + f'_dg_{sx}_{sy}',
                    (sx * (w / 2 - 0.1), sy * (d / 2 - 0.1), roof_h_eave),
                    scale=0.9, col_name=col_name, parent=g)
    return g

def build_pavilion(name, size, height, loc, col_name='亭樓'):
    """重檐亭（鐘樓/鼓樓/迎塔樓用）：台基 + 立柱 + 下檐 + 攢尖頂。"""
    g = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(g)
    g.location = loc
    to_col(g, col_name)
    box(name + '_base', (size * 1.4, size * 1.4, 0.6), (0, 0, 0.3), (0, 0, 0), M_STONE, col_name, g)
    for i in range(4):
        a = (i / 4) * math.tau + math.pi / 4
        cyl(name + f'_col{i}', 0.12, height,
            (math.cos(a) * size * 0.42, math.sin(a) * size * 0.42, 0.6 + height / 2),
            12, M_PILLAR, col_name, parent=g)
    # 下檐
    xieshan_roof(name + '_eave', size * 1.1, size * 1.1, 0.6 + height, 0.6 + height + 0.5,
                 overhang=0.3, eave_up=0.3, loc=(0, 0, 0), col_name=col_name, parent=g)
    # 攢尖頂（上層圓錐）
    cone(name + '_top', size * 0.55, 0.05, size * 0.8,
         (0, 0, 0.6 + height + 0.5 + size * 0.4), 12, M_ROOF, col_name, parent=g)
    # 寶頂
    cyl(name + '_finial', 0.06, size * 0.3, (0, 0, 0.6 + height + 0.5 + size * 0.85), 8, M_RIDGE, col_name, parent=g)
    return g

# ============================================================
# 4. 地形（依山遞高）+ 地形高度取樣（與地形生成同一套公式）
# ============================================================
SIZE_X = 64.0
SIZE_Y = 64.0
MAX_H = 12.0

def terrain_height(x, y):
    """地形表面高度（確定性，與 build_terrain 用同一公式，供建築落腳取樣）。"""
    t = (y / SIZE_Y + 0.5)                        # 歸一化 [0,1]，南端 0、北端 1
    slope = t * MAX_H                             # 依山遞高（坡度拉滿，南北高差≈MAX_H）
    ridge = math.exp(-(x * x) / 60.0) * 1.2       # 中軸微隆起（主殿最高）
    noise = (0.4 + 0.3 * math.sin(x * 0.7 + 1.3) * math.cos(y * 0.6 + 2.1)
             + 0.1 * math.sin((x + y) * 0.5))     # 確定性起伏（範圍≈0~0.8）
    return slope + ridge + noise

def build_terrain(size_x=SIZE_X, size_y=SIZE_Y):
    """起伏山勢地面：北側（後方）高、南側（山門）低，中軸兩側緩坡。"""
    sub = 64
    me = bpy.data.meshes.new('terrain')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=sub, y_segments=sub, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((size_x, size_y, 1.0)), verts=bm.verts)
    for v in bm.verts:
        v.co.z = terrain_height(v.co.x, v.co.y)
    bm.to_mesh(me); bm.free()
    # 平滑着色：消除地形面片明暗交錯的菱形格紋
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new('terrain', me)
    bpy.context.scene.collection.objects.link(ob)
    to_col(ob, '地形')
    m_ground = mat('M_ground', '#7aa068', rough=0.9)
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
    cyl('pond_water', r, 0.3, (0, 0, 0.15), 40, M_WATER, '水系', parent=g)
    # 石欄一圈
    for i in range(20):
        a = (i / 20) * math.tau
        box(f'pond_rail{i}', (0.2, 0.2, 0.7),
            (math.cos(a) * (r + 0.4), math.sin(a) * (r + 0.4), 0.35),
            (0, 0, 0), M_STONE, '水系', g)
    return g

# ============================================================
# 6. 主場景（國清寺五軸佈局，依山遞高、山門朝東、不對稱）
# ============================================================
def build_scene():
    wipe()
    make_materials()

    terrain = build_terrain()
    sky(strength=1.0)
    # 主光：偏南向照射正面（正面圖不再背光全黑）
    sun('sun', rot_deg=(50, 0, -40), power=3.5)
    # 補光：從南側（相機方向）柔和補亮建築正面與柱樑
    sun('fill', rot_deg=(65, 0, 170), power=1.6, angle=0.1, color=(1, 1, 1))

    # 建築落腳：以地形取樣高度為 g 原點（台基底面貼地）。
    # g.z = terrain_height(x, y) —— 台基底面中心在局部 z=0，底座稍下沉避免露縫。
    def place(x, y, sink=0.0):
        return terrain_height(x, y) - sink

    # 自然散落放置：五軸骨架保留，但每座建築在基準坐標上加小幅 dx/dy 偏移，
    # 並繞 Z 軸微旋轉 rot°，使建築彼此不嚴格平行、不嚴格對齊，依山就勢自然錯落。
    def settle(builder, name, bx, by, dx, dy, rot, **kw):
        x, y = bx + dx, by + dy
        g = builder(name, loc=(x, y, place(x, y)), **kw)
        if rot:
            g.rotation_euler = (0, 0, math.radians(rot))
        return g

    # ---- 放生池（圓形，不旋轉）----
    build_pond((0, -18, place(0, -18)), r=4.0)

    # ---- 鐘樓 / 鼓樓（分列放生池兩側，錯位 + 微旋）----
    settle(build_pavilion, 'bell_tower', -9.0, -18.0, -1.0, 0.5, -6, size=2.2, height=2.6, col_name='建築')
    settle(build_pavilion, 'drum_tower', 9.0, -16.0, 1.0, -0.5, 7, size=2.2, height=2.3, col_name='建築')

    # ---- 中正主軸（X≈0，由南向北依山遞高，間距拉開）----
    settle(build_hall, 'maitreya',  0, -11,  0.6, -0.4, -4, w=5.0, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')
    settle(build_hall, 'yuhua',     0,  -2, -0.5,  0.5,  5, w=5.0, d=3.2, h_wall=2.3, h_eave=2.9, h_ridge=4.1, col_name='建築')
    settle(build_hall, 'main_hall', 0,   7,  0.0,  0.0,  0, w=9.0, d=6.0, h_wall=3.2, h_eave=4.2, h_ridge=6.0,
           col_name='建築', double_roof=True, n_cols=5)
    settle(build_hall, 'yaoshi',    0,  16,  0.8,  0.6, -3, w=6.0, d=4.0, h_wall=2.6, h_eave=3.4, h_ridge=4.8, col_name='建築')
    settle(build_hall, 'guanyin',   0,  24, -0.6,  0.4,  4, w=6.0, d=4.0, h_wall=2.6, h_eave=3.4, h_ridge=4.8, col_name='建築')

    # ---- 西軸（X≈-17）----
    settle(build_hall, 'anyang',   -17, -13, -1.4,  0.6, -7, w=4.5, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')
    settle(build_hall, 'sansheng', -17,  -5,  0.8, -0.7,  6, w=4.5, d=3.2, h_wall=2.3, h_eave=2.9, h_ridge=4.1, col_name='建築')
    settle(build_hall, 'luohan',   -17,   3, -1.0,  0.7, -5, w=5.0, d=3.6, h_wall=2.4, h_eave=3.0, h_ridge=4.4, col_name='建築')
    settle(build_hall, 'library',  -17,  11,  0.6,  0.5,  4, w=6.0, d=4.0, h_wall=2.8, h_eave=3.6, h_ridge=5.2, col_name='建築')

    # ---- 東一軸（X≈+14）----
    settle(build_hall, 'juxian',    14, -9,  0.7,  0.6,  6, w=4.5, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')
    settle(build_hall, 'fangzhang', 14, -1, -0.7,  0.5, -5, w=5.0, d=3.6, h_wall=2.4, h_eave=3.0, h_ridge=4.4, col_name='建築')
    settle(build_pavilion, 'yingta', 14,  7,  0.8,  0.7,  4, size=2.4, height=3.4, col_name='建築')

    # ---- 東二軸（X≈+23）----
    settle(build_hall, 'like',   23, -7,  0.7, -0.7, -6, w=4.0, d=3.0, h_wall=2.0, h_eave=2.6, h_ridge=3.8, col_name='建築')
    settle(build_hall, 'dache',  23,  1, -0.8,  0.6,  5, w=4.5, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')
    settle(build_hall, 'xiuzhu', 23,  9,  0.9,  0.6, -4, w=4.5, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')

    # ---- 山門（朝東，東南入口，90° + 微偏 3°）----
    settle(build_hall, 'gate', 22, -26, 0, 0, -87, w=6.0, d=2.6, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')

    return terrain

# ============================================================
# 7. 渲染 + 導出
# ============================================================
def render_and_export(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    set_engine(realtime=True)
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass
    # 色彩管理：用 Standard（無色彩變換，顏色 1:1 直出），避免 AgX/Filmic 把畫面灰化；
    # 略提曝光讓畫面明快，色彩更飽和（國風淡彩感）。
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception:
        pass
    try:
        sc.view_settings.exposure = 0.15
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.image_settings.file_format = 'PNG'
    mn, mx = bbox()
    c = (mn + mx) / 2
    dist = (mx - mn).length / 2 * 2.1          # 相機拉遠，天空在畫面佔比更大
    DIRS = {
        'front': (0, -1, 0.5),
        'three_quarter': (0.7, -0.7, 0.7),
        'aerial': (0.5, -0.5, 1.0),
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
