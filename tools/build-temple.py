# -*- coding: utf-8 -*-
"""
棲心聖境 · 國風寺院 3D 建模腳本（Blender bpy，可後台運行）

用途：以 maps/guoqing-layout-reference.jpg 為參考，程序化生成國風寺院。
      山門朝東，五軸院落依山遞高、錯落排列。

運行方式（任一裝有 Blender 3.x/4.x/5.x 的機器）：
    blender --background --python build-temple.py
    blender -b --python build-temple.py

產出（默認寫到腳本同級 ../out_temple/）：
    temple.glb            —— 單文件 GLB（含材質），供 Three.js 加載
    temple.blend          —— 可繼續編輯的工程
    render_aerial.png / render_gate.png / render_main_hall.png / render_forecourt.png —— 效果圖

依賴：僅 Blender 內建，無外部包、無插件、無 MCP。
寫法遵循 Blender 5.x 官方最佳實踐：數據 API 優先、bpy.ops 用 temp_override 包裹、
        材質節點按 node.type=='BSDF_PRINCIPLED' 查找、引擎枚舉自動兼容（EEVEE/CYCLES）。
"""

import bpy
import bmesh
import math
import os
import random
import struct
import zlib
from mathutils import Vector, noise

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

def sky():
    """Warm paper sky with a softly lit horizon and no distance fog."""
    w = bpy.context.scene.world or bpy.data.worlds.new('World')
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    direction = nt.nodes.new('ShaderNodeTexCoord')
    axes = nt.nodes.new('ShaderNodeSeparateXYZ')
    gradient = nt.nodes.new('ShaderNodeValToRGB')
    gradient.color_ramp.elements[0].position = .40
    gradient.color_ramp.elements[0].color = (*rgb('#F6EBD2'), 1)
    gradient.color_ramp.elements[1].position = 1.0
    gradient.color_ramp.elements[1].color = (*rgb('#E3E9DC'), 1)
    height = nt.nodes.new('ShaderNodeMath')
    height.operation = 'MULTIPLY_ADD'
    height.inputs[1].default_value = 1.6
    height.inputs[2].default_value = 1.0
    nt.links.new(direction.outputs['Normal'], axes.inputs[0])
    nt.links.new(axes.outputs['Z'], height.inputs[0])
    nt.links.new(height.outputs[0], gradient.inputs[0])
    nt.links.new(gradient.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = .85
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
    M_ROOF   = mat('M_roof',   '#74756c', rough=0.79)   # 暖灰瓦
    M_RIDGE  = mat('M_ridge',  '#e6b84a', rough=0.45, metal=0.2)   # 明金正脊
    M_PILLAR = mat('M_pillar', '#99452b', rough=0.64)    # 鮮朱紅柱
    M_WALL   = mat('M_wall',   '#c8934d', rough=0.90)   # 淡赭黃牆
    M_STONE  = mat('M_stone',  '#a99a7e', rough=0.90)   # 白石台基
    M_WATER  = mat('M_water',  '#4e7366', rough=.27)
    water_shader = next(node for node in M_WATER.node_tree.nodes
                        if node.type == 'BSDF_PRINCIPLED')
    water_shader.inputs['Alpha'].default_value = .62
    if hasattr(M_WATER,'surface_render_method'):
        M_WATER.surface_render_method = 'BLENDED'
    else:
        M_WATER.blend_method = 'BLEND'
    M_WOOD   = mat('M_wood',   '#684529', rough=0.73)   # 木構斗拱（暖赭）

# ============================================================
# 2. 歇山式屋頂（含飛檐上翹與斗拱）
#    —— 國風建築核心構件
# ============================================================
def xieshan_roof(name, w, d, h_eave, h_ridge, overhang=0.6, eave_up=0.32,
                 loc=(0, 0, 0), col_name='屋頂', ridge_mat=None, roof_mat=None,
                 parent=None, tile_ends=False):
    """以連續曲面製作灰瓦斜坡、瓦壟、上翹檐角與兩端山牆。"""
    roof_mat = roof_mat or M_ROOF
    ridge_mat = ridge_mat or (mat('M_reference_ridge', '#797169', rough=.83)
                              if tile_ends else M_RIDGE)
    hw = w / 2 + overhang
    hd = d / 2 + overhang
    rise = min(h_ridge - h_eave, hd * 0.83)
    bays = max(12, math.ceil(2 * hw / .29))
    rows = 10
    stride = 2 * bays + 1
    verts = []
    faces = []

    # Each tile rib follows the pitch. The corner lift tapers into the roof.
    for row in range(2 * rows + 1):
        t = (row - rows) / rows
        depth = abs(t)
        for i in range(stride):
            u = 2 * i / (stride - 1) - 1
            narrowed_x = hw * (.79 + .21 * depth)
            corner_lift = eave_up * (abs(u) ** 8) * (depth ** 4)
            rib = .043 * (i % 2)
            height = rise * (1 - depth) ** 1.28 + corner_lift + rib
            verts.append((u * narrowed_x, t * hd, height))
    for row in range(2 * rows):
        for i in range(stride - 1):
            n = row * stride + i
            faces.append((n, n + 1, n + stride + 1, n + stride))
    for i in (0, stride - 1):
        gable = [row * stride + i for row in range(2 * rows + 1)]
        for row in range(2 * rows + 1):
            x, y, _ = verts[gable[row]]
            verts.append((x, y, -.10))
        base = len(verts) - len(gable)
        for row in range(2 * rows):
            side = (gable[row], gable[row + 1], base + row + 1, base + row)
            faces.append(side if i == 0 else side[::-1])

    me = bpy.data.meshes.new(name + '_roof')
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name + '_roof', me)
    _link(ob, parent, (loc[0], loc[1], loc[2] + h_eave))
    to_col(ob, col_name)
    ob.data.materials.append(roof_mat)
    if tile_ends:
        caps = LandscapeMesh()
        for end in (-1, 1):
            row = (rows + end * rows) * stride
            for i in range(1, stride, 2):
                x, y, z = verts[row + i]
                caps.limb((x, y - end*.09, z-.026), (x, y + end*.033, z-.028),
                          .071, .065, sides=10)
        caps_obj = caps.build(name + '_tile_ends',
                              [mat('M_tile_end', '#79766d', rough=.83)], ob.location)
        caps_obj.parent = parent
        to_col(caps_obj, col_name)
    box(name + '_ridge', (hw * 1.60, .22, .20),
        (loc[0], loc[1], loc[2] + h_eave + rise + .04),
        (0, 0, 0), ridge_mat, col_name, parent)
    for side, column in ((-1, 0), (1, stride - 1)):
        for end in (-1, 1):
            edge = [Vector(verts[(rows + end * row) * stride + column])
                    for row in range(rows - 2, rows + 1)]
            add_upturned_ridge(
                name + f'_upturned_ridge_{side}_{end}', edge, side, end,
                (loc[0], loc[1], loc[2] + h_eave), ridge_mat, col_name, parent)
    return ob


def add_upturned_ridge(name, edge, side, end, origin, material, col_name, parent):
    """Sweep a slim ridge along the last stretch of eave, with a slight upturn."""
    brim = edge[-1]
    path = [point + Vector((0, 0, .012)) for point in edge]
    path.extend(brim + Vector((side * dx, end * dy, dz)) for dx,dy,dz in (
        (.018, .030, .020), (.036, .058, .052), (.049, .080, .084),
    ))
    radii = (.026, .049, .055, .042, .025, .010)
    sides = 8
    verts, faces = [], []
    for i, (point, radius) in enumerate(zip(path, radii)):
        tangent = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized()
        across = tangent.cross(Vector((0, 0, 1))).normalized()
        normal = across.cross(tangent)
        for j in range(sides):
            angle = math.tau * j / sides
            verts.append(point + radius * (math.cos(angle) * across + math.sin(angle) * normal))
    faces.append(tuple(range(sides)))
    for row in range(len(path) - 1):
        for j in range(sides):
            a = row * sides + j
            b = row * sides + (j + 1) % sides
            faces.append((a, a + sides, b + sides, b))
    faces.append(tuple(range(len(verts)-1, len(verts)-sides-1, -1)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for face in mesh.polygons:
        face.use_smooth = len(face.vertices) == 4
    obj = _link(bpy.data.objects.new(name, mesh), parent, origin)
    obj.data.materials.append(material)
    to_col(obj, col_name)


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
    box(name + '_zuo', (0.28, 0.28, 0.22), (0, 0, 0.11), (0, 0, 0), wood_mat, col_name, g)
    # 兩層拱：X 向拱 + Y 向拱（十字）
    box(name + '_gong1', (0.6, 0.14, 0.15), (0, 0, 0.265), (0, 0, 0), wood_mat, col_name, g)
    box(name + '_gong2', (0.14, 0.6, 0.15), (0, 0, 0.265), (0, 0, 0), wood_mat, col_name, g)
    # 上層小升
    box(name + '_sheng', (0.20, 0.20, 0.10), (0, 0, 0.37), (0, 0, 0), wood_mat, col_name, g)
    g.scale = (scale, scale, scale)
    return g

# ============================================================
# 3. 殿宇（台基 + 牆體 + 朱柱 + 歇山頂 + 斗拱）
# ============================================================
def build_hall(name, w, d, h_wall, h_eave, h_ridge, loc, col_name='殿堂',
               double_roof=False, n_cols=3, passage=False, open_front=False,
               shrine_bay=False, rear_window=False):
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
    face = 1 if passage else -1
    # 台基
    box(name + '_base', (w + 0.8, d + 0.8, 0.6), (0, 0, 0.3), (0, 0, 0), M_STONE, col_name, g)
    z = 0.6
    # 牆體（黃牆）
    if passage:
        # Each pier is a separate solid. The opening is clear through both faces.
        opening = 2.45
        pier = (w - opening) / 2
        for side in (-1, 1):
            box(name + f'_pier_{side}', (pier, d, h_wall),
                (side * (opening + pier) / 2, 0, z + h_wall / 2),
                material=M_WALL, col_name=col_name, parent=g)
        box(name + '_lintel', (opening + .25, d + .12, .32),
            (0, 0, z + h_wall - .16), material=M_WOOD, col_name=col_name, parent=g)
        for side in (-1, 1):
            x = side * (opening + pier) / 2
            box(f'gate_stone_skirt_{side}', (pier + .09,d + .12,.33),
                (x,0,z+.165), material=M_STONE,col_name=col_name,parent=g)
            box(f'gate_architrave_{side}',(.155,.22,h_wall-.36),
                (side*(opening/2+.045),d/2+.046,z+(h_wall-.36)/2),material=M_PILLAR,
                col_name=col_name,parent=g)
        build_gate_leaves(g, opening, d/2, z, col_name)
        mount_plaque(g, d/2 + .12, z + h_wall - .27, col_name)
    elif open_front:
        if rear_window == 'back':
            build_room_window(g, w, h_wall, (0,d/2,0), 0, col_name)
        else:
            box(name + '_back',(w,.17,h_wall),(0,d/2,z+h_wall/2),
                material=M_WALL,col_name=col_name,parent=g)
        for side in (-1,1):
            if rear_window == 'sides':
                build_room_window(g, d, h_wall, (side*w/2,0,0), side*math.pi/2, col_name)
            else:
                box(f'{name}_side_{side}',(.17,d,h_wall),(side*w/2,0,z+h_wall/2),
                    material=M_WALL,col_name=col_name,parent=g)
    else:
        panel_back = M_WALL
        if shrine_bay:
            panel_back = mat('M_shrine_lattice_shadow', '#574034')
            bay = w / n_cols * 1.40
            box(name + '_back_wall', (w,.22,h_wall), (0,d/2-.11,z+h_wall/2),
                material=panel_back, col_name=col_name, parent=g)
            for side in (-1, 1):
                box(name + f'_end_wall_{side}', (.22,d,h_wall),
                    (side*(w/2-.11),0,z+h_wall/2),
                    material=M_WALL, col_name=col_name, parent=g)
                box(name + f'_facade_wall_{side}', ((w-bay)/2,.22,h_wall),
                    (side*(w+bay)/4,-d/2+.11,z+h_wall/2),
                    material=M_PILLAR, col_name=col_name, parent=g)
            box(name + '_bay_header', (bay+.24,.24,.44), (0,-d/2,z+h_wall-.25),
                material=M_WOOD, col_name=col_name, parent=g)
            build_buddha_shrine(g, (0,-d/2+.88,z), col_name)
        else:
            box(name + '_wall', (w, d, h_wall), (0, 0, z + h_wall / 2),
                material=M_WALL, col_name=col_name, parent=g)
        # Recessed-looking timber door and openwork lattice panels sit just
        # forward of the plaster, so they remain readable from the approach.
        for i in range(n_cols):
            if shrine_bay and i == n_cols // 2:
                continue
            x = -w / 2 + w * (i + .5) / n_cols
            panel_w = w / n_cols * .73
            box(name + f'_panel_{i}', (panel_w, .07, h_wall * .71),
                (x, face*(d/2+.045), z+h_wall*.42), material=M_WOOD, col_name=col_name, parent=g)
            box(name + f'_lattice_back_{i}', (panel_w*.83, .035, h_wall*.40),
                (x,face*(d/2+.090),z+h_wall*.53), material=panel_back, col_name=col_name, parent=g)
            for k in range(-2,3):
                box(name + f'_lattice_{i}_{k}', (.026,.044,h_wall*.40),
                    (x+k*panel_w*.145,face*(d/2+.111),z+h_wall*.53), material=M_WOOD, col_name=col_name, parent=g)
            for k in (-1,0,1):
                box(name + f'_lattice_cross_{i}_{k}', (panel_w*.83,.046,.025),
                    (x,face*(d/2+.117),z+h_wall*(.53+k*.105)), material=M_WOOD, col_name=col_name, parent=g)

    # 正面朱柱（沿 X 向排列，貼前牆，加粗外移更醒目）
    posts = [-w / 2 + w * (i / (n_cols - 1) if open_front else (i + .5) / n_cols)
             for i in range(n_cols)]
    if shrine_bay:
        posts[n_cols//2:n_cols//2+1] = [-bay/2-.06, bay/2+.06]
    for i, x in enumerate(posts):
        if passage and abs(x) < 1.24:
            continue
        cyl(name + f'_col{i}', 0.18, h_wall, (x,face*(d/2+.10),z+h_wall/2),
            16, M_PILLAR, col_name, parent=g)
        if shrine_bay:
            cyl(name + f'_column_foot_{i}', .236, .18, (x,face*(d/2+.10),z+.09),
                16, M_STONE, col_name, parent=g)
    # 屋頂
    roof_h_eave = z + h_wall
    if double_roof:
        box(name + '_upper_wall', (w * .64, d * .63, .83),
            (0, 0, roof_h_eave + .30), (0, 0, 0), M_WOOD, col_name, g)
        xieshan_roof(name, w + 0.8, d + 0.8, roof_h_eave, roof_h_eave + 0.7,
                     loc=(0, 0, 0), col_name=col_name, parent=g, tile_ends=shrine_bay)
        xieshan_roof(name + '_upper', w * 0.66, d * 0.66,
                     roof_h_eave + 0.7, roof_h_eave + h_ridge, overhang=0.4,
                     loc=(0, 0, 0), col_name=col_name, parent=g, tile_ends=shrine_bay)
    else:
        xieshan_roof(name, w, d, roof_h_eave, roof_h_eave + h_ridge,
                     loc=(0, 0, 0), col_name=col_name, parent=g, tile_ends=passage)
    # A continuous timber plate joins the corner brackets below the roof.
    box(name + '_eave_plate', (w + .32, d + .32, .16), (0, 0, roof_h_eave - .08),
        material=M_WOOD, col_name=col_name, parent=g)
    # 斗拱（轉角四處，托於屋簷下）
    for sx in (-1, 1):
        for sy in (-1, 1):
            dougong(name + f'_dg_{sx}_{sy}',
                    (sx * (w / 2 - 0.1), sy * (d / 2 - 0.1), roof_h_eave - .48),
                    scale=0.9, col_name=col_name, parent=g)
    return g

def build_pavilion(name, size, height, loc, col_name='亭樓', single_roof=False):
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
    xieshan_roof(name + '_eave', size * 1.1, size * 1.1, 0.6 + height,
                 0.6 + height + (.79 if single_roof else .5),
                 overhang=.32 if single_roof else .30,eave_up=.22 if single_roof else .19,
                 loc=(0,0,0),col_name=col_name,parent=g,
                 tile_ends=single_roof)
    if single_roof:
        return g
    # 攢尖頂（上層圓錐）
    cone(name + '_top', size * 0.55, 0.05, size * 0.8,
         (0, 0, 0.6 + height + 0.5 + size * 0.4), 12, M_ROOF, col_name, parent=g)
    # 寶頂
    cyl(name + '_finial', 0.06, size * 0.3, (0, 0, 0.6 + height + 0.5 + size * 0.89), 8, M_RIDGE, col_name, parent=g)
    return g

# ============================================================
# 4. 地形（依山遞高）+ 地形高度取樣（與地形生成同一套公式）
# ============================================================
SIZE_X = 64.0
SIZE_Y = 64.0
MAX_H = 12.0

def natural_height(x, y):
    """地形表面高度（確定性，與 build_terrain 用同一公式，供建築落腳取樣）。"""
    t = (y / SIZE_Y + 0.5)                        # 歸一化 [0,1]，南端 0、北端 1
    slope = t * MAX_H                             # 依山遞高（坡度拉滿，南北高差≈MAX_H）
    ridge = math.exp(-(x * x) / 60.0) * 1.2       # 中軸微隆起（主殿最高）
    noise = (0.4 + 0.3 * math.sin(x * 0.7 + 1.3) * math.cos(y * 0.6 + 2.1)
             + 0.1 * math.sin((x + y) * 0.5))     # 確定性起伏（範圍≈0~0.8）
    # A wooded ridge rises behind the last terrace; the forecourt keeps its grade.
    rear = max(0, min(1, (y-26)/14))
    shoulder = math.exp(-((x+10)/19)**2)
    mountain = rear*rear*(3-2*rear)*shoulder*(8.2+2.1*math.sin(x*.31+y*.14))
    return slope + ridge + noise + mountain

PADS = []
PATH_TREADS = []

def footprint(x, y, cx, cy, angle):
    c, sn = math.cos(angle), math.sin(angle)
    dx, dy = x-cx, y-cy
    return dx*c+dy*sn, -dx*sn+dy*c

def ground_height(x, y):
    height = natural_height(x, y)
    # Excavate the front creek bed before grading the banks.
    creek_center = -36.0 + math.sin(x*.11)*.85
    creek_weight = max(0,1-abs(y-creek_center)/3.45)
    height -= 1.05*creek_weight**2
    influence = 0.0
    surface = height
    for cx,cy,w,d,angle,level in (*PADS,*PATH_TREADS):
        u,v = footprint(x,y,cx,cy,angle)
        edge = max(abs(u)-w/2,abs(v)-d/2)
        t = min(1,max(0,1-edge/1.15))
        weight=t*t*(3-2*t)
        if weight > influence:
            influence,surface=weight,level
    return height+(surface-height)*influence

def grade_pad(name,x,y,w,d,angle=0):
    c,sn=math.cos(angle),math.sin(angle)
    elevations=[natural_height(x+u*c-v*sn,y+u*sn+v*c)
                for u in (-w/2,0,w/2) for v in (-d/2,0,d/2)]
    level=natural_height(x,y)
    PADS.append((x,y,w+.65,d+.65,angle,level-.035))
    bottom=min(level-.33,*elevations)-.24
    # The retaining block has a real bearing face extending into the slope.
    box(name+'_retaining',(w+.55,d+.55,level-bottom),(x,y,(level+bottom)/2),
        (0,0,angle),M_STONE,'地形')
    return level

def build_gate_leaves(parent, opening, edge, level, layer):
    timber = mat('M_gate_planks', '#965b45', rough=.86)
    seams = mat('M_gate_plank_seams', '#673d30', rough=.84)
    brass = mat('M_gate_hardware', '#a38856', rough=.54, metal=.29)
    for side in (-1, 1):
        leaf = _link(bpy.data.objects.new(f'gate_leaf_{side}', None), parent,
                     (side*(opening/2-.025), edge-.035, level),
                     (0,0,-side*math.radians(12)))
        to_col(leaf, layer)
        box(f'gate_leaf_board_{side}', (.095,1.12,2.19), (0,-.56,1.115),
            material=timber, col_name=layer, parent=leaf)
        for face in (-1, 1):
            studs = LandscapeMesh()
            for j in range(1, 6):
                u = -.055 - j*.167
                box(f'gate_leaf_seam_{side}_{face}_{j}', (.009,.010,2.12), (face*.049,u,1.115),
                    material=seams, col_name=layer, parent=leaf)
            for j in range(6):
                u = -.09 - j*.185
                for z in (.25,1.19,1.99):
                    studs.limb((face*.047,u,z),(face*.065,u,z),.020,.015,sides=8)
            stud_mesh = studs.build(f'gate_leaf_studs_{side}_{face}', [brass], (0,0,0))
            stud_mesh.parent = leaf
            to_col(stud_mesh, layer)
            cyl(f'gate_leaf_handle_plate_{side}_{face}', .066,.024,
                (face*.055,-.83,1.15), 16, brass, layer, rot=(0,math.pi/2,0), parent=leaf)
            profile = [(.068+.012*math.cos(i*math.tau/8), .012*math.sin(i*math.tau/8))
                       for i in range(9)]
            censer_revolve(f'gate_leaf_ring_{side}_{face}', profile, leaf,
                           (face*.079,-.83,1.07), brass, sides=20, rotation=(0,math.pi/2,0),
                           col_name=layer)


def mount_plaque(parent,y,z,layer):
    path=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','maps','plaque.png')
    img=bpy.data.images.load(path,check_existing=True)
    img.pack()
    m=mat('M_plaque_calligraphy','#ffffff')
    tree=m.node_tree
    principled=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=img
    tree.links.new(tex.outputs['Color'],principled.inputs['Base Color'])
    tree.links.new(tex.outputs['Alpha'],principled.inputs['Alpha'])
    if hasattr(m,'surface_render_method'):
        m.surface_render_method='DITHERED'
    elif hasattr(m,'blend_method'):
        m.blend_method='BLEND'
    w = 2.27
    h = w * img.size[1] / img.size[0]
    # The approved brush artwork reads right-to-left. Reorder the four UV
    # strips for a left-to-right reading while preserving every brush stroke.
    source_u = [x / img.size[0] for x in (0, 514, 985, 1511, img.size[0])]
    wood = mat('M_gate_plaque_wood', '#876043', rough=.78)
    gilding = mat('M_gate_plaque_trim', '#b89450', rough=.65, metal=.18)
    for side in (1, -1):
        suffix = '' if side == 1 else '_inside'
        box('qixin_plaque_wood' + suffix, (2.60,.11,.65), (0,side*y,z),
            material=wood,col_name=layer,parent=parent)
        for edge in (-1, 1):
            box('qixin_plaque_rim_h' + suffix, (2.57,.025,.025), (0,side*(y+.057),z+edge*.303),
                material=gilding,col_name=layer,parent=parent)
            box('qixin_plaque_rim_v' + suffix, (.025,.025,.58), (edge*1.273,side*(y+.057),z),
                material=gilding,col_name=layer,parent=parent)
        verts, faces, coords = [], [], []
        cursor = -w / 2
        # A viewer facing the outer +Y surface has local -X as screen right.
        for glyph in reversed(range(4)):
            u0,u1 = source_u[glyph:glyph+2]
            next_cursor = cursor + w * (u1-u0)
            left,right = -side*cursor,-side*next_cursor
            n = len(verts)
            verts.extend(((left,0,-h/2),(right,0,-h/2),(right,0,h/2),(left,0,h/2)))
            faces.append(tuple(range(n,n+4)))
            coords.extend(((u0,0),(u1,0),(u1,1),(u0,1)))
            cursor = next_cursor
        name = 'qixin_plaque_calligraphy' + suffix
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        uv = mesh.uv_layers.new()
        for loop in mesh.loops:
            uv.data[loop.index].uv = coords[loop.vertex_index]
        ob = _link(bpy.data.objects.new(name,mesh),parent,(0,side*(y+.061),z))
        ob.data.materials.append(m)
        to_col(ob,layer)


def build_terrain(size_x=SIZE_X, size_y=SIZE_Y):
    """起伏山勢地面：北側（後方）高、南側（山門）低，中軸兩側緩坡。"""
    sub = 200
    me = bpy.data.meshes.new('terrain')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=sub, y_segments=sub, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((size_x*.55, size_y*.70, 1.0)), verts=bm.verts)
    for v in bm.verts:
        v.co.z = ground_height(v.co.x, v.co.y)
    bm.to_mesh(me); bm.free()
    # 平滑着色：消除地形面片明暗交錯的菱形格紋
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new('terrain', me)
    bpy.context.scene.collection.objects.link(ob)
    to_col(ob, '地形')
    m_ground = mat('M_ground', '#728057', rough=0.95)
    # Paint grass in broad blended patches that also survive the GLB export.
    ink = me.color_attributes.new(name='terrain_ink', type='BYTE_COLOR', domain='POINT')
    greens = [rgb(color) for color in ('#5c6347','#828a5e','#9a916d')]
    distant_greens = [rgb(color) for color in ('#8b9e92','#a8b8a7')]
    for vertex in me.vertices:
        x,y,_ = vertex.co
        weight = .5+.24*math.sin(x*.43+y*.16)+.21*math.cos(y*.31-x*.25)
        low,high = greens[:2] if weight < .65 else greens[1:]
        t = weight/.65 if weight < .65 else (weight-.65)/.35
        tone = tuple(a+(b-a)*t for a,b in zip(low,high))
        distance = min(1,max(0,(y-25)/15))
        distance = distance*distance*(3-2*distance)
        ridge = [a+(b-a)*weight for a,b in zip(*distant_greens)]
        tone = tuple(a+(b-a)*distance for a,b in zip(tone,ridge))
        ink.data[vertex.index].color = (*tone,1.0)
    nodes = m_ground.node_tree.nodes
    painted = nodes.new('ShaderNodeVertexColor')
    painted.layer_name = ink.name
    shader = next(node for node in nodes if node.type == 'BSDF_PRINCIPLED')
    m_ground.node_tree.links.new(painted.outputs['Color'],shader.inputs['Base Color'])
    ob.data.materials.append(m_ground)
    return ob

# ============================================================
# 5. 放生池
# ============================================================
def build_pond(loc, r=4.0):
    layer = '水系'
    pond = _link(bpy.data.objects.new('pond',None),None,loc)
    to_col(pond,layer)
    half_length = .75*r
    waterline = .315
    stone = mat('M_pond_balustrade','#b4aa94',rough=.88)
    edge = mat('M_pond_coping','#a39a82',rough=.90)
    bed = mat('M_pond_bed','#465041',rough=.97)
    box('pond_basin',(2*r+.56,2*half_length+.56,.18),(0,0,.09),
        material=bed,col_name=layer,parent=pond)
    # One flat surface keeps the rim crisp and lets the submerged stone bed show through.
    mesh = bpy.data.meshes.new('pond_water')
    mesh.from_pydata([(-r,-half_length,0),(r,-half_length,0),(r,half_length,0),(-r,half_length,0)],
                     [],[(0,1,2,3)])
    mesh.update()
    surface = _link(bpy.data.objects.new('pond_water',mesh),pond,(0,0,waterline))
    surface.data.materials.append(M_WATER)
    to_col(surface,layer)

    # Keep the railing below standing eye height with open bays above the sill.
    caps = LandscapeMesh()
    def balustrade(axis, offset, span, bays):
        stem = 'pond_long' if axis == 'x' else 'pond_end'
        def point(across, along, height):
            return (across,along,height) if axis == 'x' else (along,across,height)
        def size(across, along, height):
            return point(across,along,height)
        side = 1 if offset > 0 else -1
        box(f'{stem}_coping_{side}',size(.34,span+.30,.26),point(offset,0,.22),
            material=edge,col_name=layer,parent=pond)
        box(f'{stem}_rail_{side}',size(.17,span,.105),point(offset,0,.76),
            material=stone,col_name=layer,parent=pond)
        box(f'{stem}_rail_lower_{side}',size(.13,span,.080),point(offset,0,.469),
            material=stone,col_name=layer,parent=pond)
        for i in range(bays+1):
            if axis == 'y' and i in (0,bays):
                continue
            along = span*(i/bays-.5)
            box(f'{stem}_post_{side}_{i}',size(.214,.214,.51),point(offset,along,.605),
                material=stone,col_name=layer,parent=pond)
            caps.block((.255,.255,.067),point(offset,along,.873),0)
            caps.foliage(point(offset,along,.968),(.085,.085,.087),0,random.Random(7),10)
        for i in range(bays):
            along = span*((i+.5)/bays-.5)
            box(f'{stem}_post_panel_{side}_{i}',size(.085,.25,.26),point(offset,along,.605),
                material=edge,col_name=layer,parent=pond)
    # The inner faces meet just outside the water; corner posts belong to the sides.
    for side in (-1,1):
        balustrade('x',side*(r+.14),2*(half_length+.14),6)
        balustrade('y',side*(half_length+.14),2*(r+.14),8)
    caps.build('pond_post_caps',[stone],(0,0,0),pond,layer)

    rng = random.Random(921)
    pebbles = LandscapeMesh()
    for i in range(180):
        x,y = rng.uniform(-r+.13,r-.13),rng.uniform(-half_length+.11,half_length-.11)
        width = rng.uniform(.075,.28)
        pebbles.foliage((x,y,.187),(width,width*.68,rng.uniform(.018,.047)),i%3,rng,7)
    pebbles.build('pond_pebble_bed',[
        mat('M_pond_pebble_green','#65705a'), mat('M_pond_pebble_gray','#7d7a64'),
        mat('M_pond_pebble_silt','#595c4c'),
    ],(0,0,0),pond,layer)
    build_pond_plants(pond,r,half_length,waterline,layer)
    build_pond_koi(pond,layer)
    return pond


def build_pond_plants(pond, r, half_length, waterline, layer):
    rng = random.Random(473)
    disks, stalks, blooms = LandscapeMesh(), LandscapeMesh(), LandscapeMesh()
    for side in (-1,1):
        for i in range(13):
            x = side*(r-rng.uniform(.32,1.29))
            y = rng.uniform(-half_length+.38,half_length-.35)
            z = waterline+rng.uniform(.055,.43)
            radius = rng.uniform(.155,.315)
            turn = rng.uniform(0,math.tau)
            center = (x,y,z+.013)
            stalks.limb((x-.13,y+.06,waterline-.03),(x,y,z),.011,.007,6)
            start = len(disks.vertices)
            disks.vertices.append(center)
            for j in range(17):
                angle = turn+j*math.tau/16
                reach = radius*(.56 if j in (0,16) else rng.uniform(.89,1.08))
                disks.vertices.append((x+reach*math.cos(angle),y+reach*math.sin(angle),
                                       z+reach*.17*math.cos(angle+turn)+rng.uniform(-.022,.018)))
            for j in range(16):
                disks.faces.append((start,start+j+1,start+j+2))
                disks.colors.append(i%2)
            if i%4 == 0:
                tip = (x+.14,y+.085,z+.21)
                stalks.limb((x,y,waterline),tip,.010,.007,6)
                blooms.foliage(tip,(.061,.061,.057),0,rng)
                for j in range(6):
                    angle = math.tau*j/6
                    blooms.foliage((tip[0]+.052*math.cos(angle),tip[1]+.052*math.sin(angle),tip[2]+.014),
                                   (.038,.038,.056),1,rng,7)
    leaves = [mat('M_pond_lotus_0','#b39a59',rough=.87),mat('M_pond_lotus_1','#997846',rough=.89)]
    for material in leaves:
        material.use_backface_culling = False
    disks.build('pond_lotus_leaves',leaves,(0,0,0),pond,layer)
    stalks.build('pond_lotus_stalks',[mat('M_pond_stalk','#85744e')],(0,0,0),pond,layer)
    blooms.build('pond_lotus_blooms',[
        mat('M_pond_bloom_0','#b0884c'), mat('M_pond_bloom_1','#d1a65d'),
    ],(0,0,0),pond,layer)


def build_pond_koi(pond,layer):
    ivory = mat('M_pond_koi_ivory','#ded3b4',rough=.58)
    orange = mat('M_pond_koi_orange','#c36b42',rough=.58)
    for i,(x,y,angle) in enumerate(((-1.19,.28,.64),(.36,-.92,1.3),(1.33,1.18,-.56))):
        koi = _link(bpy.data.objects.new(f'pond_koi_{i}',None),pond,(x,y,.26),(0,0,angle))
        to_col(koi,layer)
        mesh = LandscapeMesh()
        profile = ((-.26,.011),(-.17,.041),(-.045,.069),(.065,.062),(.16,.038),(.22,.012))
        rings = [[(along,radius*math.cos(j*math.tau/9),radius*.49*math.sin(j*math.tau/9))
                  for j in range(9)] for along,radius in profile]
        # The rings advance along X; each ring's winding faces down the length of the fish.
        mesh.rings(rings,0)
        for stripe in (3+i*2,4+i*2,29,30,31,32,33,34,35):
            mesh.colors[stripe] = 1
        mesh.rings([[(-.23,-.022,-.002),(-.23,.022,-.002),(-.23,0,.014)],
                    [(-.36,-.09,-.006),(-.36,.09,-.006),(-.37,0,.016)]],1)
        mesh.build(f'pond_koi_body_{i}',[ivory,orange],(0,0,0),koi,layer)

def add_walk(name,points,width):
    """Level treads and retaining depth, with the same elevations in the terrain mesh."""
    station=0
    for (ax,ay,az),(bx,by,bz) in zip(points,points[1:]):
        dx,dy=bx-ax,by-ay
        length=math.hypot(dx,dy)
        if length<.02:
            continue
        steps=max(1,math.ceil(length/.46),math.ceil(abs(bz-az)/.17))
        angle=math.atan2(-dx,dy)
        for i in range(steps):
            mid=(i+.5)/steps
            x,y=ax+dx*mid,ay+dy*mid
            top=az+(bz-az)*(i+1)/steps
            bottom=min(natural_height(x,y)-.42,top-.48)
            box(f'{name}_{station:03}',(width,length/steps+.035,top-bottom),
                (x,y,(top+bottom)/2),(0,0,angle),M_STONE,'石徑')
            PATH_TREADS.append((x,y,width+.28,length/steps+.16,angle,top-.29))
            station+=1


def mark_visitor_route(routes, start, end, points):
    """Export the exact bends used to build the path as glTF node transforms."""
    name = f'guide_{start}_{end}'
    branch = _link(bpy.data.objects.new(name, None), routes, (0,0,0))
    for index, point in enumerate(points):
        _link(bpy.data.objects.new(f'{name}_{index:02}', None), branch, point)

def build_gate_wall(gate, start, end, side):
    """Build the wall and its tile coping as one continuous cross-section."""
    angle = gate.rotation_euler.z
    along = Vector((math.cos(angle), math.sin(angle)))
    across = Vector((-along.y, along.x))
    origin = gate.location.xy
    height_start = natural_height(*(origin + along * start)) + 1.55
    height_end = natural_height(*(origin + along * end)) + 1.55
    vertices, faces, materials = [], [], []
    station_count = 9
    section_size = 9
    for i in range(station_count):
        t = i / (station_count - 1)
        center = origin + along * (start + (end - start) * t)
        bottom = min(natural_height(*center), ground_height(*center)) - .34
        top = height_start + (height_end - height_start) * t
        profile = (
            (-.185, bottom), (.185, bottom), (.185, top - .035),
            (.26, top - .035), (.26, top + .045), (0, top + .14),
            (-.26, top + .045), (-.26, top - .035), (-.185, top - .035),
        )
        for offset, height in profile:
            point = center + across * offset
            vertices.append((point.x, point.y, height))
    for i in range(station_count - 1):
        for j in range(section_size):
            a = i * section_size + j
            b = i * section_size + (j + 1) % section_size
            faces.append((a, b, b + section_size, a + section_size))
            materials.append(1 if 2 <= j <= 7 else 0)
    for end_index in (0, station_count - 1):
        base = end_index * section_size
        for material, indices in enumerate(((0, 1, 2, 8), (2, 3, 4, 5, 6, 7, 8))):
            face = tuple(base + point for point in indices)
            faces.append(face if end_index else face[::-1])
            materials.append(material)
    name = f'approach_wall_{side}'
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = _link(bpy.data.objects.new(name, mesh), None, (0, 0, 0))
    obj.data.materials.append(M_WALL)
    obj.data.materials.append(M_ROOF)
    for polygon, material in zip(mesh.polygons, materials):
        polygon.material_index = material
    to_col(obj, '圍牆')


def build_forecourt(gate,pond_level,maitreya):
    # The gate's local +Y is its front. Rotate both thresholds with the building.
    gx,gy,gz=gate.location
    turn=gate.rotation_euler.z
    forward=Vector((-math.sin(turn),math.cos(turn)))
    front=(gx+1.66*forward.x,gy+1.66*forward.y,gz+.60)
    back=(gx-1.66*forward.x,gy-1.66*forward.y,gz+.60)
    bridge_x,bridge_y=29.0,-36.2
    water=mat('M_creek','#698e90',rough=.36)
    banks = []
    for i in range(-31,32):
        y = -36 + math.sin(i * .11) * .85
        z = natural_height(i,y) - .54
        banks.extend([(i,y-1.75,z),(i,y+1.75,z)])
    creek = bpy.data.meshes.new('creek_surface')
    creek.from_pydata(banks,[],[(i,i+2,i+3,i+1) for i in range(0,len(banks)-2,2)])
    creek.update()
    creek_obj = _link(bpy.data.objects.new('creek_surface',creek),None,(0,0,0))
    creek_obj.data.materials.append(water)
    to_col(creek_obj,'水系')
    def bridge_level(offset):
        return natural_height(bridge_x,bridge_y+offset)+.12+.98*(1-(offset/3.5)**2)
    bridge=[(bridge_x,bridge_y+i*.5,bridge_level(i*.5)) for i in range(-7,8)]
    deck_width=2.15
    for i,(a,b) in enumerate(zip(bridge,bridge[1:])):
        x,y,z=(sum(v)/2 for v in zip(a,b))
        pitch=math.atan2(b[2]-a[2],b[1]-a[1])
        box(f'fenggan_deck_{i}',(deck_width,.53,.27),(x,y,z-.13),(pitch,0,0),M_STONE,'石徑')
        for side in (-1,1):
            box(f'fenggan_rail_{side}_{i}',(.13,.53,.18),
                (x+side*.99,y,z+.35),(pitch,0,0),M_STONE,'石徑')
            if i%3==0:
                box(f'fenggan_post_{side}_{i}',(.22,.24,.47),
                    (x+side*.99,y,z+.22),material=M_STONE,col_name='石徑')
    bridge_landing=bridge[-1][2]
    apron=front[2]-.22
    pave_terrace('temple_terrace_gate_apron',(23.55,27.25,-28.05,-24.42),apron,6,5)
    build_gate_pebbles(apron)
    pave_terrace('temple_terrace_bridge',(27.5,31.3,-32.7,-29.8),bridge_landing,5,4)
    pave_terrace('temple_terrace_gate',(15.45,19.65,-27.45,-24.45),gz+.58,6,4)
    outside = [
        bridge[-1],(29,-30.45,bridge_landing-.025),(27.18,gy,apron-.024),
        (24.54,front[1],apron-.024),front
    ]
    add_walk('approach_outer',outside,1.9)
    inside = [
        back,(16.3,gy,gz+.55),(10.8,-23.8,gz+.65),
        (6.45,-23.3,pond_level+.28),(5.1,-23.15,pond_level+.28),
        (5.35,-21.8,pond_level+.31)
    ]
    add_walk('approach_inner',inside,1.84)
    edge=pond_level+.31
    pave_terrace('temple_terrace_pool',(4.56,7.50,-21.96,-14.60),edge,4,10)
    add_walk('pond_side_path',[
        (0,-21.8,edge),(5.35,-21.8,edge),(5.35,-14.75,edge),
        (3.6,-14.75,edge),(0,-14.75,edge)
    ],1.42)
    mx,my,mz=maitreya.location
    add_walk('pond_to_front_hall',[(0,-14.75,pond_level+.31),(mx,my-2.17,mz+.60)],1.82)
    build_gate_wall(gate, -7.82, -2.98, 'north')
    build_gate_wall(gate, 2.98, 7.82, 'south')
    bamboo=mat('M_bamboo','#4e693d',rough=.89)
    leaves=mat('M_bamboo_leaf','#788d58',rough=.91)
    for i in range(23):
        x=14.1+(i%9)*.62
        y=gy+(-1 if i%2 else 1)*(2.8+(i%5)*.39)
        if any(math.hypot(x-a,y-b) < 1.4 for _,spots,_ in ANCIENT_TREE_PAIRS for a,b in spots):
            continue
        floor=natural_height(x,y)
        h=1.75+(i%6)*.34
        cyl(f'bamboo_{i}',.047,h,(x,y,floor+h/2),7,bamboo,'植被',rot=(.065,.04,0))
        for j in range(3):
            box(f'bamboo_leaf_{i}_{j}',(.63,.17,.07),
                (x+.16,y,floor+h*(.60+j*.12)),(0,.27,i+j),leaves,'植被')
    pavilion_x,pavilion_y=9.2,-30.8
    base=grade_pad('hanshi',pavilion_x,pavilion_y,3,3)
    build_pavilion('hanshi',2.3,2.2,(pavilion_x,pavilion_y,base),col_name='建築')
    tx,ty=-12.3,-30.5
    z=grade_pad('sui_pagoda',tx,ty,3.5,3.5)
    for i in range(7):
        r=1.5-i*.135
        cyl(f'sui_tier_{i}',r,.64,(tx,ty,z+i*.84+.32),8,M_STONE,'建築')
        cyl(f'sui_eave_{i}',r*1.19,.18,(tx,ty,z+i*.84+.72),8,M_ROOF,'建築')
    cyl('sui_finial',.16,.71,(tx,ty,z+6.15),10,M_RIDGE,'建築')
    return outside[3:] + [(gx,gy,gz+.6)] + inside

# Paired across the local court or approach axis. The final forecourt pair
# includes the opposite planting position for the unpaired circle in the sketch.
ANCIENT_TREE_PAIRS = (
    ('metasequoia', ((-8.4, 19.7), (8.4, 19.7)), 6.9),
    ('ginkgo', ((-9.0, -6.1), (9.0, -6.1)), 5.3),
    ('pine', ((17.5, -29.9), (17.5, -22.1)), 4.8),
    ('metasequoia', ((26.0, -33.4), (26.0, -18.6)), 5.9),
)


class LandscapeMesh:
    """Batch the branch tubes and irregular foliage volumes into one mesh."""
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.colors = []

    def rings(self, rings, color):
        count = len(rings[0])
        start = len(self.vertices)
        self.vertices.extend(p for ring in rings for p in ring)
        self.faces.append(tuple(start + i for i in reversed(range(count))))
        for row in range(len(rings) - 1):
            for j in range(count):
                i = start + row * count + j
                k = start + row * count + (j + 1) % count
                self.faces.append((i, k, k + count, i + count))
        end = start + (len(rings) - 1) * count
        self.faces.append(tuple(end + i for i in range(count)))
        self.colors.extend([color] * ((len(rings) - 1) * count + 2))

    def block(self, size, center, color):
        x,y,z = center
        a,b,c = (axis/2 for axis in size)
        self.rings([[(x-a,y-b,h),(x+a,y-b,h),(x+a,y+b,h),(x-a,y+b,h)]
                    for h in (z-c,z+c)], color)

    def limb(self, a, b, r1, r2, sides=7):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        reference = Vector((0, 0, 1)) if abs(axis.y) > .999 else Vector((0, 1, 0))
        u = axis.cross(reference).normalized()
        v = axis.cross(u)
        directions = [u * math.cos(i * math.tau / sides) + v * math.sin(i * math.tau / sides)
                      for i in range(sides)]
        self.rings([[center + direction * radius for direction in directions]
                    for center, radius in ((a, r1), (b, r2))], 0)

    def foliage(self, center, size, color, rng, sides=8):
        x, y, z = center
        rx, ry, rz = size
        rings = []
        for height, width in ((-.85, .31), (-.48, .84), (.04, 1), (.56, .78), (.92, .28)):
            ring = []
            for i in range(sides):
                a = i * math.tau / sides
                wobble = rng.uniform(.81, 1.16)
                ring.append((x + rx * width * wobble * math.cos(a),
                             y + ry * width * wobble * math.sin(a),
                             z + rz * (height + rng.uniform(-.11, .11))))
            rings.append(ring)
        self.rings(rings, color)

    def build(self, name, materials, location, parent=None, layer='植被', smooth=True):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for material in materials:
            mesh.materials.append(material)
        for poly, color in zip(mesh.polygons, self.colors):
            poly.material_index = color
            poly.use_smooth = smooth
        mesh.update()
        obj = _link(bpy.data.objects.new(name, mesh), parent, location)
        to_col(obj, layer)
        return obj


def ancient_tree(name, species, x, y, h, materials, rng):
    tree = LandscapeMesh()
    # Trunks thicken into visible roots. The pine leans into its broad lateral crown.
    spread = {'pine': .62, 'ginkgo': .46, 'metasequoia': .34, 'bodhi': .68}[species]
    bent = .12 if species == 'pine' else .035
    trunk = [(0, 0, -.3), (.026*h, -.035*h, .23*h),
             (bent*h, -.025*h, .58*h), (.055*h, 0, .94*h)]
    radius = h * {'pine': .071, 'ginkgo': .071, 'metasequoia': .064, 'bodhi': .118}[species]
    for step, (r1, r2) in enumerate(((1.14, .78), (.79, .40), (.41, .048))):
        tree.limb(trunk[step], trunk[step+1], radius*r1, radius*r2, 11)
    roots = 10 if species == 'bodhi' else 6
    for i in range(roots):
        angle = math.tau*i/roots + rng.uniform(-.17, .17)
        dx, dy = math.cos(angle), math.sin(angle)
        if species == 'bodhi':
            reach = rng.uniform(.20,.29)*h
            knee = (dx*reach*.53,dy*reach*.53,.035*h)
            tree.limb((dx*radius*.32,dy*radius*.32,.13*h),knee,radius*.47,radius*.28,9)
            root_ground = ground_height(x+dx*reach,y+dy*reach)-ground_height(x,y)
            tree.limb(knee,(dx*reach,dy*reach,root_ground+.025),radius*.28,radius*.035,9)
        else:
            tree.limb((0,0,.075*h),(dx*h*.17,dy*h*.15,-.15),radius*.61,radius*.09)

    levels = 5 if species == 'metasequoia' else 4
    for level in range(levels):
        ratio = level/(levels - 1)
        z = h * (.39 + ratio*.48)
        radius_at_level = spread*h*((1-.75*ratio) if species == 'metasequoia' else (.72+.18*math.sin(ratio*math.pi)-.40*ratio))
        branches = 5 if ratio < .8 else 4
        for branch in range(branches):
            a = math.tau*(branch/branches + level*.17) + rng.uniform(-.25,.25)
            reach = radius_at_level*rng.uniform(.76,1.10)
            ex, ey = reach*math.cos(a), reach*math.sin(a)
            elbow = (.56*ex, .56*ey, z+.045*h)
            tip = (ex, ey, z+h*(.075 if species == 'pine' else .125))
            tree.limb((bent*h*.45, 0, z-.075*h), elbow, radius*(.47-.23*ratio), radius*.18)
            tree.limb(elbow, tip, radius*.19, radius*.045)
            for _ in range(4):
                lx = tip[0]+rng.uniform(-.11,.11)*h
                ly = tip[1]+rng.uniform(-.11,.11)*h
                lz = tip[2]+rng.uniform(-.055,.08)*h
                clump = h*rng.uniform(.11,.18)
                depth = {'pine': .49, 'ginkgo': .92, 'metasequoia': 1.24, 'bodhi': .79}[species]
                tree.foliage((lx,ly,lz), (clump,clump*.87,clump*depth),
                             rng.choices((1,2,3,4),(2,5,5,2))[0], rng)
    for _ in range(5):
        tree.foliage((rng.uniform(-.11,.11)*h,rng.uniform(-.10,.10)*h,h*rng.uniform(.86,1.0)),
                     (.145*h,.13*h,.12*h),rng.randint(2,4),rng)
    return tree.build(name, materials, (x,y,ground_height(x,y)-.065))


def planting_clear(x, y, clearance):
    for cx, cy, width, length, angle, _ in (*PADS, *PATH_TREADS):
        u, v = footprint(x,y,cx,cy,angle)
        if abs(u) < width/2 + clearance and abs(v) < length/2 + clearance:
            return False
    # Keep outer bridge and the gate's two wall strips legible.
    return not (abs(x-29)<clearance+1.2 and -40.2-clearance<y<-32.2+clearance)


def build_landscape(bodhi_position):
    rng = random.Random(5791)
    bark = mat('M_tree_bark', '#59452f', rough=.96)
    palette = {
        'pine': ('#283e30','#465e35','#667843','#879255'),
        'ginkgo': ('#766333','#ac8436','#d0a647','#e8bf60'),
        'metasequoia': ('#464931','#697148','#88944d','#aaa45c'),
        'bodhi': ('#354e31','#52713b','#74924d','#92a860'),
        'understory': ('#334431','#536442','#71844c','#88945b',
                        '#696039','#977335','#b58a3e','#d1a653',
                        '#694731','#905035','#ad6539','#bd824d'),
        'distant': ('#809489','#8fa298','#a3b2a5','#b2c1af',
                    '#879a8d','#99aa98','#a8b7a5','#b7c4b3',
                    '#8d9b89','#9fac99','#aebba8','#bdc9b6'),
    }
    colors = {key: [bark]+[mat(f'M_{key}_{i}', color, rough=.94)
                            for i,color in enumerate(values)]
              for key,values in palette.items()}
    roots = []
    for pair, (species, spots, height) in enumerate(ANCIENT_TREE_PAIRS, 1):
        for side, (x,y) in enumerate(spots,1):
            ancient_tree(f'ancient_{species}_{pair}_{side}',species,x,y,
                         height*(1 if side == 1 else .96),colors[species],rng)
            roots.append((x,y))

    ancient_tree('ancient_bodhi', 'bodhi', *bodhi_position, 4.6, colors['bodhi'], random.Random(1907))
    roots.append(bodhi_position)

    # Group lighter vegetation by zones. Each zone can be culled as one mesh.
    distant = LandscapeMesh()
    for zone, (x0,x1,y0,y1) in enumerate((
        (-33,-12,-34,13), (-33,34,20,43), (25,34,-26,24),
        (-12,25,-34,21), (-32,31,-44,-38),
    )):
        understory = LandscapeMesh()
        for _ in range(198):
            x,y = rng.uniform(x0,x1),rng.uniform(y0,y1)
            if not planting_clear(x,y,1.12) or any(math.hypot(x-a,y-b)<2.25 for a,b in roots):
                continue
            if abs(y - (-36+math.sin(x*.11)*.85)) < 2.3:
                continue
            if 20.8<x<23.1 and -34<y<-18:
                continue
            patch = .5 + .21*math.sin(x*.27+y*.23) + .16*math.cos(x*.43-y*.18)
            blush = patch + rng.uniform(-.24,.24)
            leaf_family = 0 if blush < .45 else (4 if blush < .66 else 8)
            height = rng.uniform(.44,2.7 if zone in (0,1,2) else 1.75)
            z = ground_height(x,y)-.1
            width = rng.uniform(.52,.91)*height
            grove = distant if y > 33 + 2*math.sin(x*.2) else understory
            grove.limb((x,y,z), (x+.11*height,y,z+.73*height), .085*height, .03*height, 5)
            for _ in range(4):
                dx,dy = rng.uniform(-.56,.56)*width,rng.uniform(-.56,.56)*width
                factor = rng.uniform(.46,.82)
                grove.foliage((x+dx,y+dy,z+height*rng.uniform(.53,.92)),
                              (width*factor,width*factor,height*.36),leaf_family+rng.randint(1,4),rng,6)
        understory.build(f'woodland_{zone+1}', colors['understory'], (0,0,0))
    distant.build('woodland_distant', colors['distant'], (0,0,0))


def censer_revolve(name, profile, parent, location, material, sides=48, rotation=(0,0,0), col_name='殿前'):
    verts = [(r*math.cos(i*math.tau/sides), r*math.sin(i*math.tau/sides), z)
             for r,z in profile for i in range(sides)]
    faces = []
    for row in range(len(profile)-1):
        for i in range(sides):
            a = row*sides+i
            b = row*sides+(i+1)%sides
            faces.append((a,b,b+sides,a+sides))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = _link(bpy.data.objects.new(name, mesh), parent, location, rotation)
    obj.data.materials.append(material)
    for face in obj.data.polygons:
        face.use_smooth = True
    to_col(obj, col_name)
    return obj


def dress_bell_pavilion(pavilion):
    layer = '建築'
    patina = mat('M_bell_bronze','#73674a',rough=.58,metal=.2)
    trim = mat('M_bell_raised_bronze','#a48656',rough=.66,metal=.16)
    rope = mat('M_bell_rope','#a38b61',rough=.91)
    for side in (-1,1):
        for end in (-1,1):
            x,y = side*.653,end*.653
            cyl(f'bell_column_foot_{side}_{end}',.20,.14,(x,y,.67),16,M_STONE,layer,parent=pavilion)
            dougong(f'bell_dg_{side}_{end}',(x,y,2.80),scale=.92,col_name=layer,parent=pavilion)
        box(f'bell_side_rail_{side}',(.12,1.8,.13),(side*1.12,0,1.11),
            material=M_STONE,col_name=layer,parent=pavilion)
        for i,y in enumerate((-.86,0,.86)):
            box(f'bell_side_post_{side}_{i}',(.16,.16,.54),(side*1.12,y,.88),
                material=M_STONE,col_name=layer,parent=pavilion)
    box('bell_crossbeam',(1.93,.18,.21),(0,0,2.86),material=M_WOOD,col_name=layer,parent=pavilion)
    box('bell_striker_beam',(.16,1.80,.15),(0,-.40,2.73),
        material=M_WOOD,col_name=layer,parent=pavilion)
    body = ((.37,.13),(.385,.05),(.46,.01),(.477,.047),(.448,.126),(.393,.21),
            (.366,.42),(.352,.66),(.318,.82),(.247,.93),(.066,.967),(.052,.96))
    censer_revolve('temple_bell',body,pavilion,(0,0,1.52),patina,sides=48,col_name=layer)
    for index,(height,radius) in enumerate(((.079,.469),(.196,.405),(.439,.367),(.685,.350),(.823,.321))):
        profile = ((radius-.006,height-.017),(radius+.012,height-.010),
                   (radius+.012,height+.010),(radius-.006,height+.017))
        censer_revolve(f'bell_bronze_band_{index}',profile,pavilion,(0,0,1.52),trim,sides=48,col_name=layer)
    bosses = LandscapeMesh()
    rng = random.Random(619)
    for row,(height,radius) in enumerate(((.48,.366),(.57,.361),(.65,.354))):
        for i in range(16):
            angle = math.tau*(i+.5*(row%2))/16
            bosses.foliage((radius*math.cos(angle),radius*math.sin(angle),1.52+height),
                           (.018,.018,.018),0,rng,6)
    bosses.build('bell_bronze_bosses',[trim],(0,0,0),pavilion,layer)
    hanger = ((.085,.013),(.069,.079),(.050,.14),(.069,.19),(.039,.244))
    censer_revolve('bell_hanger',hanger,pavilion,(0,0,2.48),trim,sides=20,col_name=layer)
    cyl('bell_hanger_pin',.046,.17,(0,0,2.72),12,patina,layer,parent=pavilion)

    striker = _link(bpy.data.objects.new('bell_striker',None),pavilion,(0,-.97,1.78))
    to_col(striker,layer)
    cyl('bell_striker_bar',.105,.73,(0,0,0),16,M_WOOD,layer,
        rot=(math.pi/2,0,0),parent=striker)
    for i,y in enumerate((-.21,.21)):
        cyl(f'bell_striker_binding_{i}',.108,.047,(0,y,0),16,trim,layer,
            rot=(math.pi/2,0,0),parent=striker)
        cyl(f'bell_striker_rope_{i}',.014,.79,(0,y,.469),8,rope,layer,parent=striker)


def build_bodhi_cushion(level):
    origin = (16.15,12.06,level)
    straw = mat('M_bodhi_weave','#bb9a61',rough=.92)
    braid = mat('M_bodhi_weave_edge','#a08152',rough=.96)
    cushion = censer_revolve('bodhi_cushion',[(0,.006),(.36,.006),(.43,.022),(.446,.045),
                             (.438,.074),(.398,.102),(.29,.108),(0,.108)],
                             None,origin,straw,sides=40,col_name='植被')
    for index,(r,z) in enumerate(((.430,.025),(.447,.047),(.436,.072),(.397,.100))):
        censer_revolve(f'bodhi_cushion_braid_{index}',[
            (r+.006*math.cos(i*math.tau/8),z+.005*math.sin(i*math.tau/8))
            for i in range(9)],cushion,(0,0,0),braid,sides=40,col_name='植被')


def build_buddha_shrine(parent, location, layer):
    shrine = _link(bpy.data.objects.new('main_hall_shrine', None), parent, location)
    to_col(shrine, layer)
    gold = mat('M_buddha_gold', '#d9a441', rough=.54, metal=.22,
               emit='#ffb84d', emit_strength=.60)
    edge = mat('M_buddha_gilt_edge', '#dbad61', rough=.56, metal=.18,
               emit='#b47b3d', emit_strength=.25)
    bronze = mat('M_buddha_lotus_bronze', '#926234', rough=.61, metal=.22)
    shadow = mat('M_buddha_mandorla_field', '#3a2415', rough=.83)
    amber = mat('M_buddha_mandorla_amber', '#a66329', rough=.77,
                emit='#ffc978', emit_strength=.22)
    light = bpy.data.lights.new('shrine_glow', 'POINT')
    light.color = rgb('#ffc978')
    light.energy = 38
    light.shadow_soft_size = .45
    to_col(_link(bpy.data.objects.new('shrine_glow', light), shrine, (0,-.72,2.38)), layer)
    box('shrine_altar_plinth', (1.73,.85,.13), (0,.03,.065),
        material=M_STONE, col_name=layer, parent=shrine)
    box('shrine_altar_wood', (1.54,.73,.46), (0,.03,.36),
        material=M_WOOD, col_name=layer, parent=shrine)
    box('shrine_altar_lip', (1.72,.85,.10), (0,.03,.64),
        material=M_PILLAR, col_name=layer, parent=shrine)
    for end in (-1, 1):
        box(f'shrine_altar_border_{end}', (1.38,.02,.024), (0,-.344,.36+end*.15),
            material=bronze, col_name=layer, parent=shrine)

    def turned(name, profile, at, finish, depth=1):
        obj = censer_revolve('shrine_' + name, profile, shrine, at, finish,
                             sides=28, col_name=layer)
        obj.scale.y = depth
        return obj

    def rounded(name, at, size, finish, tilt=0):
        profile = [(size[0]*math.sin(i*math.pi/12), -size[2]*math.cos(i*math.pi/12))
                   for i in range(13)]
        obj = turned(name, profile, at, finish, depth=size[1]/size[0])
        obj.rotation_euler.y = tilt
        return obj

    outline = ((.22,.83),(.42,.90),(.59,1.06),(.70,1.27),(.75,1.52),
               (.74,1.78),(.66,2.04),(.54,2.23),(.40,2.37),(.26,2.48),
               (.12,2.61),(.04,2.72))
    border = [(-x, z) for x,z in outline] + [(0,2.78)] + list(reversed(outline))
    for name, width, height, y, finish in (
        ('mandorla_rim',1,1,.268,edge),
        ('mandorla_field',.93,.971,.257,amber),
        ('mandorla_inner_rim',.80,.89,.246,bronze),
        ('mandorla_inner_field',.76,.865,.235,shadow),
    ):
        points = [(x*width,y,.81+(z-.81)*height) for x,z in reversed(border)]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], [tuple(range(len(points)))])
        mesh.update()
        obj = _link(bpy.data.objects.new('shrine_'+name, mesh), shrine, (0,0,0))
        obj.data.materials.append(finish)
        to_col(obj, layer)

    turned('lotus_base',[(0,.69),(.55,.69),(.57,.73),(.49,.79),(.56,.85),
                         (.62,.92),(.60,.97),(.52,1.01),(0,1.01)],(0,0,0),bronze,.67)
    for i in range(16):
        angle = i*math.tau/16
        petal = rounded(f'lotus_petal_{i}',(.54*math.cos(angle),.36*math.sin(angle),.891),
                        (.088,.065,.123), edge if i % 2 else gold, tilt=.38)
        petal.rotation_euler.z = angle

    turned('seated_robe',[(0,1.00),(.45,1.00),(.53,1.08),(.49,1.18),(.37,1.27),
                           (.32,1.44),(.36,1.63),(.34,1.78),(.23,1.86),
                           (.115,1.91),(.095,1.99),(0,1.99)],(0,-.044,0),gold,.60)
    for side in (-1, 1):
        rounded(f'folded_leg_{side}',(side*.24,-.215,1.141),(.29,.135,.108),gold,side*.14)
        rounded(f'robe_sleeve_{side}',(side*.334,-.087,1.464),(.097,.105,.234),gold,-side*.28)
        rounded(f'elongated_ear_{side}',(side*.146,-.072,2.088),(.036,.043,.098),gold)
        rounded(f'eyelid_{side}',(side*.062,-.247,2.117),(.037,.012,.008),bronze,-side*.09)
    rounded('lower_hand',(0,-.272,1.30),(.173,.073,.045),edge)
    rounded('upper_hand',(0,-.288,1.345),(.131,.062,.044),gold)
    turned('face',[(0,1.945),(.073,1.945),(.118,1.978),(.143,2.027),
                   (.159,2.103),(.156,2.176),(.126,2.232),(0,2.253)],(0,-.082,0),gold,1.06)
    rounded('nose',(0,-.248,2.073),(.021,.026,.043),gold)
    rounded('hair_cap',(0,-.061,2.211),(.151,.149,.092),bronze)
    rounded('ushnisha',(0,-.056,2.287),(.070,.072,.077),bronze)


def build_room_window(room, wall_span, height, center, angle, layer):
    suffix = 'back' if angle == 0 else ('west' if angle < 0 else 'east')
    name = f'{room.name}_{suffix}'
    frame_root = _link(bpy.data.objects.new(name,None),room,center,(0,0,angle))
    to_col(frame_root,layer)
    width = 1.68
    bottom, top = 1.48, 2.76
    frame = LandscapeMesh()
    for side in (-1,1):
        box(f'{name}_window_side_wall_{side}', ((wall_span-width)/2,.17,height),
            (side*(wall_span+width)/4,0,.6+height/2),material=M_WALL,col_name=layer,parent=frame_root)
    for panel, (low, high) in enumerate(((.60,bottom),(top,.60+height))):
        box(f'{name}_window_wall_{panel}', (width+.025,.17,high-low),(0,0,(low+high)/2),
            material=M_WALL,col_name=layer,parent=frame_root)
    for x in (-.83,-.55,-.275,0,.275,.55,.83):
        frame.block((.056,.084,top-bottom),(x,-.125,(bottom+top)/2),0)
    for z in (bottom,1.63,2.42,2.59,top):
        frame.block((width,.084,.058),(0,-.125,z),0)
    frame.build(name+'_window_lattice',[M_PILLAR],(0,0,0),frame_root,layer,smooth=False)


def build_room_furnishings(room, w, d, library):
    name = room.name
    layer = '建築'
    plank = mat('M_room_lacquer','#99583e',rough=.75)
    trim = mat('M_room_gilt','#bb9157',rough=.63,metal=.15)
    paper = mat('M_sutra_paper','#c49c63',rough=.92)
    binding = mat('M_sutra_binding','#9d794f',rough=.85)
    bronze = mat('M_room_vase','#677263',rough=.56,metal=.12)
    lantern = mat('M_library_lantern_paper','#d0aa67',rough=.88,
                  emit='#e9b877',emit_strength=.72)
    details = LandscapeMesh()
    pieces = [plank,M_WOOD,paper,binding,trim,lantern]

    def furniture(size, center, height):
        width, depth = size
        x,y = center
        details.block((width,depth,.10),(x,y,height),0)
        for u in (-1,1):
            for v in (-1,1):
                details.block((.09,.09,height-.65),(x+u*(width/2-.095),y+v*(depth/2-.095),
                              (.6+height-.05)/2),1)

    def books(x,y,z,count,width,depth):
        for i in range(count):
            offset = (.012,.033,-.013)[i%3]
            details.block((width,depth,.030),(x+offset,y,z+i*.041),2)
            details.block((width+.027,depth+.024,.012),(x+offset,y,z+i*.041+.019),3)

    if library:
        for section in range(4):
            y = -1.23+section*.72
            details.block((.085,.75,2.14),(-w/2+.19,y,1.69),1)
            details.block((.48,.72,.56),(-w/2+.38,y,.89),0)
            for z in (1.17,1.61,2.05,2.49,2.77):
                details.block((.50,.72,.052),(-w/2+.38,y,z),0)
                if z < 2.77:
                    for offset in (-.155,.155):
                        books(-w/2+.39,y+offset,z+.05,5,.37,.256)
        for y in (-1.58,-.85,-.13,.59,1.30):
            details.block((.48,.052,2.21),(-w/2+.39,y,1.72),0)
        for index,y in enumerate((-.89,-.55)):
            box(f'library_ladder_rail_{index}',(.053,.055,1.86),(-w/2+.84,y,1.54),
                (0,-.22,0),plank,layer,room)
        for index in range(6):
            details.block((.064,.39,.043),(-w/2+1.01-index*.061,-.72,.79+index*.28),0)
        furniture((1.68,.86),(.36,.52),1.33)
        furniture((.44,.34),(.36,-.24),.96)
        books(.10,.49,1.40,4,.55,.34)
        books(.67,.74,1.40,2,.37,.29)
        details.block((.28,.28,.34),(.78,.92,2.62),5)
        for z in (2.43,2.80):
            details.block((.36,.36,.052),(.78,.92,z),1)
        for x in (.628,.932):
            for y in (.768,1.072):
                details.block((.026,.026,.38),(x,y,2.62),0)
        details.block((.018,.018,.54),(.78,.92,3.04),4)
    else:
        # This node is the mount point for the six lamps created from local records.
        box('memorial_table',(3.25,.68,.12),(0,.66,1.45),
            material=plank,col_name=layer,parent=room)
        details.block((2.72,.13,.59),(0,.377,1.08),0)
        details.block((2.42,.032,.38),(0,.296,1.08),1)
        for side in (-1,1):
            details.block((.15,.55,.79),(side*1.37,.66,1.005),1)
            details.block((2.46,.028,.021),(0,.273,1.08+side*.20),4)
            furniture((.32,.34),(side*1.89,1.03),1.40)
        petals = LandscapeMesh()
        rng = random.Random(219)
        for i in range(-2,3):
            petal = LandscapeMesh()
            petal.foliage((0,0,0),(.050,.020,.105),0,rng,8)
            relief = petal.build(f'memorial_lotus_petal_{i}',[trim],
                                 (i*.085,.271,1.12-abs(i)*.029),room,layer)
            relief.rotation_euler.y = i*.62
        petals.limb((-.24,.263,1.00),(.24,.263,1.00),.015,.015)
        petals.build('memorial_lotus_base',[trim],(0,0,0),room,layer)
        panel = mat('M_memorial_wall_inset','#c6ab85',rough=.93)
        box('memorial_wall_inset',(2.44,.04,1.39),(0,d/2-.096,2.29),
            material=panel,col_name=layer,parent=room)
        for side in (-1,1):
            details.block((2.55,.06,.059),(0,d/2-.135,2.29+side*.729),0)
            details.block((.066,.06,1.50),(side*1.26,d/2-.135,2.29),0)

    beam_height = 3.14 if library else 2.99
    for row in range(3):
        details.block((w-.14,.12,.124),(0,(row-1)*(d-.29)/2,beam_height),0)
    for i in range(13):
        details.block((.055,d-.13,.088),((i-6)*(w-.25)/12,0,beam_height+.074),1)
    details.build(name+'_furnishings',pieces,(0,0,0),room,layer,smooth=False)
    tile = LandscapeMesh()
    tile_w,tile_d = (w-.16)/10,(d-.12)/7
    for i in range(10):
        for j in range(7):
            tile.block((tile_w-.011,tile_d-.011,.011),
                       ((i-4.5)*tile_w,(j-3)*tile_d,.603),(i*7+j*5)%3)
    tile.build(name+'_interior_floor',[
        mat('M_room_floor_gray','#a49a89'),mat('M_room_floor_light','#aba190'),
        mat('M_room_floor_warm','#a89a85'),
        ],(0,0,0),room,layer,smooth=False)
    vases = ((1.02,.77,1.38),) if library else ((-1.89,1.03,1.45),(1.89,1.03,1.45))
    flowers = LandscapeMesh()
    stems = LandscapeMesh()
    rng = random.Random(122)
    for index,(x,y,z) in enumerate(vases):
        censer_revolve(f'{name}_vase_{index}',[(0,0),(.068,0),(.104,.054),
                       (.101,.117),(.05,.175),(.061,.194),(.042,.194),(.036,.11),(0,.094)],
                       room,(x,y,z),bronze,sides=20,col_name=layer)
        for i in range(5):
            tip = (x+(i-2)*.064,y+rng.uniform(-.085,.075),z+.36+rng.uniform(0,.20))
            stems.limb((x,y,z+.155),tip,.008,.003)
            flowers.foliage(tip,(.043,.032,.043),0,rng,7)
    stems.build(name+'_vase_branches',[M_WOOD],(0,0,0),room,layer)
    flowers.build(name+'_vase_flowers',[mat('M_room_flowers','#e6ce9c')],
                  (0,0,0),room,layer)

    eye = (1.84,-3.43,2.04) if library else (.12,-3.44,2.01)
    target = (-.55,.61,1.84) if library else (0,.65,1.48)
    for suffix,point in (('view_eye',eye),('view_target',target)):
        to_col(_link(bpy.data.objects.new(f'{name}_{suffix}',None),room,point),layer)


def build_rear_gallery(level):
    center = (-4.25,11.82,level)
    layer = '建築'
    gallery = _link(bpy.data.objects.new('rear_gallery',None),None,center)
    to_col(gallery,layer)
    wood = mat('M_gallery_lacquer','#9f5940',rough=.82)
    plaster = mat('M_gallery_plaster','#c9b396',rough=.90)
    box('rear_gallery_wall',(6.2,.20,2.14),(0,-.80,1.07),
        material=plaster,col_name=layer,parent=gallery)
    box('rear_gallery_stone_skirt',(6.23,.23,.28),(0,-.79,.14),
        material=M_STONE,col_name=layer,parent=gallery)
    lattice = LandscapeMesh()
    for i in range(4):
        x = -2.32 + i*1.54
        box(f'rear_gallery_window_{i}',(.99,.046,.77),(x,-.686,1.25),
            material=M_WOOD,col_name=layer,parent=gallery)
        for step in range(-3,4):
            lattice.block((.026,.032,.76),(x+step*.121,-.650,1.25),0)
        for step in (-1,0,1):
            lattice.block((.99,.036,.028),(x,-.650,1.25+step*.19),0)
    lattice.build('rear_gallery_lattice',[wood],(0,0,0),gallery,layer,smooth=False)
    for i in range(5):
        x = -3.08+1.54*i
        cyl(f'rear_gallery_col{i}',.089,2.18,(x,.83,1.11),16,wood,layer,parent=gallery)
        cyl(f'rear_gallery_foot_{i}',.155,.16,(x,.83,.08),14,M_STONE,layer,parent=gallery)
        dougong(f'rear_gallery_dg_{i}',(x,.83,1.95),scale=.68,col_name=layer,parent=gallery)
    box('rear_gallery_beam',(6.41,.19,.18),(0,.83,2.16),
        material=M_WOOD,col_name=layer,parent=gallery)
    xieshan_roof('rear_gallery',6.3,1.80,2.22,3.05,overhang=.31,eave_up=.19,
                 col_name=layer,parent=gallery,tile_ends=True)


def pave_terrace(name, bounds, level, nx, ny, slab_materials=None, retaining=False):
    left,right,front,back=bounds
    cx,cy=(left+right)/2,(front+back)/2
    w,d=right-left,back-front
    bottom=min(level-.32,*(natural_height(x,y) for x in (left,right) for y in (front,back)))-.17
    box(name,(w,d,level-.014-bottom),(cx,cy,(level-.014+bottom)/2),
        material=M_STONE,col_name='石臺')
    PADS.append((cx,cy,w+.12,d+.12,0,level-.15))
    if retaining:
        courses = LandscapeMesh()
        thickness = min(level-bottom-.04, .98)
        for row in range(3):
            for i in range(nx+1):
                start = max(left,left+(i-(row%2)*.5)*w/nx)
                end = min(right,left+(i+1-(row%2)*.5)*w/nx)
                if end-start > .025:
                    courses.block((end-start-.018,.051,thickness/3-.014),
                                  ((start+end)/2,front,level-.034-(row+.5)*thickness/3),
                                  (i+row*2)%3)
        courses.build(name+'_retaining_courses',[
            mat('M_retaining_gray','#938b7b',rough=.91),
            mat('M_retaining_warm','#9a9180',rough=.91),
            mat('M_retaining_light','#a49a88',rough=.91),
        ],(0,0,0),layer='石臺',smooth=False)
    if slab_materials is None:
        slab_materials = [mat('M_court_stone','#a89b88',rough=.92),
                          mat('M_court_stone_light','#aea291',rough=.92),
                          mat('M_court_stone_warm','#a29481',rough=.94)]
    verts,faces=[],[]
    dw,dd=w/nx,d/ny
    for iy in range(ny):
        for ix in range(nx):
            x,y=left+ix*dw,front+iy*dd
            n=len(verts)
            verts.extend(((x+.009,y+.009,level),(x+dw-.009,y+.009,level),
                          (x+dw-.009,y+dd-.009,level),(x+.009,y+dd-.009,level)))
            faces.append((n,n+1,n+2,n+3))
    mesh=bpy.data.meshes.new(name+'_flags')
    mesh.from_pydata(verts,[],faces)
    for material in slab_materials:
        mesh.materials.append(material)
    choices = random.Random(name).choices(range(len(slab_materials)),weights=(6,2,2),k=len(mesh.polygons))
    for row,index in zip(mesh.polygons,choices):
        row.material_index = index
    mesh.update()
    obj=_link(bpy.data.objects.new(mesh.name,mesh),None,(0,0,0))
    to_col(obj,'石臺')


def build_gate_pebbles(level):
    stones = LandscapeMesh()
    rng = random.Random(238)
    for side in (-1,1):
        for ix in range(23):
            for iy in range(4):
                x=24.05+ix*.125+rng.uniform(-.024,.024)
                y=-26.06+side*(.63+iy*.111)+rng.uniform(-.025,.025)
                r=rng.uniform(.043,.067)
                stones.foliage((x,y,level+.002),(r,r*.78,.021),rng.choice((0,1,2)),rng,6)
    stones.build('gate_pebble_bands',[
        mat('M_pebble_warm','#8f8170',rough=.96), M_STONE,
        mat('M_pebble_slate','#736f64',rough=.94)
    ],(0,0,0))


def build_main_hall_court(level):
    stones = [mat(f'M_forehall_flags_{i}',color,rough=.92)
              for i,color in enumerate(('#afa28e','#b2a590','#ab9e8c'))]
    for i,(bounds,nx,ny) in enumerate((
        ((-6.75,6.75,.76,2.72),18,3),
        ((3.85,6.75,-2.15,.76),4,4), ((-6.75,-3.85,-2.15,.76),4,4),
    )):
        pave_terrace(f'main_hall_court_{i}',bounds,level,nx,ny,stones,retaining=i==0)


def build_hall_lanterns(level):
    stone = mat('M_hall_lantern_stone', '#aaa694', rough=.82)
    paper = mat('M_hall_lantern_paper', '#ac7745', rough=.86,
                emit='#ffc978', emit_strength=.22)
    for side, x in (('west', -1.50), ('east', 3.05)):
        name = f'hall_lantern_{side}'
        lantern = _link(bpy.data.objects.new(name, None), None, (x, 2.34, level))
        to_col(lantern, '殿前')
        for part, width, depth, height in (
            ('plinth', .47, .12, .06), ('foot', .34, .07, .155),
            ('sill', .35, .075, .67), ('lintel', .37, .075, .94),
            ('finial', .12, .09, 1.16),
        ):
            box(f'{name}_{part}', (width, width, depth), (0,0,height),
                material=stone, col_name='殿前', parent=lantern)
        cyl(f'{name}_shaft', .102, .45, (0,0,.42), seg=8,
            material=stone, col_name='殿前', parent=lantern)
        box(f'{name}_shade', (.19,.19,.21), (0,0,.805),
            material=paper, col_name='殿前', parent=lantern)
        for x_sign in (-1, 1):
            for y_sign in (-1, 1):
                box(f'{name}_post_{x_sign}_{y_sign}', (.045,.045,.25),
                    (x_sign*.134,y_sign*.134,.805), material=stone,
                    col_name='殿前', parent=lantern)
        cone(f'{name}_cap', .285, .083, .19, (0,0,1.055), seg=4,
             material=stone, col_name='殿前', parent=lantern).rotation_euler.z = math.pi/4


def scatter_court_leaves(hall_level):
    leaves = LandscapeMesh()
    rng = random.Random(382)
    apron = bpy.data.objects['temple_terrace_gate_apron_flags']
    gate_level = apron.data.vertices[0].co.z
    for left, right, front, back, level, count in (
        (23.7,27.1,-27.92,-27.34,gate_level,15),
        (23.7,27.1,-25.18,-24.55,gate_level,13),
        (-6.62,-4.02,.95,2.20,hall_level,15),
        (4.55,6.59,.93,2.30,hall_level,13),
    ):
        for _ in range(count):
            x, y = rng.uniform(left,right), rng.uniform(front,back)
            size = rng.uniform(.032,.064)
            angle = rng.uniform(0,math.tau)
            tip = Vector((math.cos(angle)*size,math.sin(angle)*size,0))
            cross = Vector((-tip.y,tip.x,0))
            center = Vector((x,y,level+.01))
            ridge = center + Vector((0,0,.004))
            leaves.rings([
                [center+tip,center+cross*.68-tip*.2,center-tip,
                 center-cross*.68-tip*.2],
                [ridge+tip*.24,ridge+cross*.19,ridge-tip*.24,ridge-cross*.19],
            ], rng.randrange(3))
    leaves.build('court_autumn_leaves', [
        mat('M_leaf_litter_ochre','#c68a38'),
        mat('M_leaf_litter_russet','#a7522d'),
        mat('M_leaf_litter_gold','#dfae5a'),
    ], (0,0,0), layer='殿前', smooth=False)


def build_censer(x,y,level):
    g=_link(bpy.data.objects.new('main_hall_censer',None),None,(x,y,level))
    to_col(g,'殿前')
    bronze=mat('M_censer_bronze','#746a4c',rough=.68,metal=.09)
    dark=mat('M_censer_patina','#4f644c',rough=.75,metal=.07)
    gilt=mat('M_censer_gilt','#a9864d',rough=.62,metal=.10)
    ash=mat('M_censer_ash','#d0c6ae',rough=.98)
    painted_bronze=mat('M_censer_belly','#ffffff',rough=.68,metal=.09)
    belly=censer_revolve('censer_belly',(
        (.18,.25),(.27,.32),(.42,.39),(.53,.50),(.56,.62),(.54,.72),(.48,.82),
        (.45,.88),(.49,.94),(.50,.97),(.44,.97),(.41,.92),(.41,.81),(.34,.73)
    ),g,(0,0,0),painted_bronze)
    patina = belly.data.color_attributes.new(name='bronze_patina',type='BYTE_COLOR',domain='POINT')
    gold,green = rgb('#99835a'),rgb('#536952')
    for vertex in belly.data.vertices:
        grain = noise.noise_vector(vertex.co * 13.0)[0]
        oxide = min(.85,max(.08,.45 + .48*grain + .37*(.62-vertex.co.z)))
        patina.data[vertex.index].color = (*(a+(b-a)*oxide for a,b in zip(gold,green)),1.0)
    nodes = painted_bronze.node_tree.nodes
    painted = nodes.new('ShaderNodeVertexColor')
    painted.layer_name = patina.name
    shader = next(node for node in nodes if node.type == 'BSDF_PRINCIPLED')
    painted_bronze.node_tree.links.new(painted.outputs['Color'],shader.inputs['Base Color'])
    censer_revolve('censer_rim',((.48,.91),(.51,.94),(.514,.965),(.50,.985),
        (.439,.985),(.427,.965),(.431,.94)),g,(0,0,0),gilt)
    censer_revolve('censer_ornament_band',((.537,.682),(.557,.692),(.553,.756),(.53,.767)),
        g,(0,0,0),dark)
    cyl('censer_ash',.412,.048,(0,0,.843),48,ash,'殿前',parent=g)
    censer_revolve('censer_lotus_base',((.53,0),(.59,.055),(.56,.12),(.51,.147),(.44,.16)),
        g,(0,0,0),dark)
    for i in range(3):
        a = i*math.tau/3
        cone(f'censer_foot_{i}',.11,.082,.30,(.35*math.cos(a),.35*math.sin(a),.19),
             12,dark,'殿前',parent=g)
        cyl(f'censer_toe_{i}',.121,.08,(.395*math.cos(a),.395*math.sin(a),.12),
            12,bronze,'殿前',parent=g)
    for i in range(12):
        a = i*math.tau/12
        cone(f'censer_lotus_petal_{i}',.066,.018,.18,(.50*math.cos(a),.50*math.sin(a),.15),
             8,gilt,'殿前',parent=g)
    ring = tuple((.145+.029*math.cos(i*math.tau/12),.029*math.sin(i*math.tau/12)) for i in range(13))
    for side in (-1,1):
        censer_revolve(f'censer_scroll_{side}',ring,g,(side*.53,0,.866),bronze,32,
                       rotation=(math.pi/2,0,0))
        box(f'censer_ear_joint_{side}',(.15,.085,.16),(side*.495,0,.78),
            material=dark,col_name='殿前',parent=g)


def textured_material(name, tint, profile):
    """Pack two small seamless textures so the same surface works in Blender and glTF."""
    size = 192
    shifts = {'stone': (1, 1, 3), 'wood': (4, 1, 19), 'tile': (2, 3, 43), 'plaster': (1, 1, 31)}
    fx, fy, seed = shifts[profile]
    base = tuple(int(tint[i:i+2],16) for i in (1,3,5))

    def grain(u,v):
        a,b = u*math.tau, v*math.tau
        coarse = noise.noise_vector(Vector((math.cos(a)+seed, math.sin(a), math.cos(b)+math.sin(b))), noise_basis='PERLIN_ORIGINAL').x
        fine = noise.noise_vector(Vector((3*math.cos(3*a)+seed, 3*math.sin(3*a), 3*math.cos(3*b)+3*math.sin(3*b))), noise_basis='PERLIN_ORIGINAL').y
        if profile == 'wood':
            fibers = math.sin(31*a+2.2*coarse+.44*math.sin(b))
            return .44*coarse + .22*fine + .20*fibers
        if profile == 'tile':
            return .65*coarse+.26*fine+.05*math.sin(12*b+3.1*coarse)
        if profile == 'plaster':
            return .86*coarse+.29*fine+.11*math.sin(5*a+1.2*coarse)
        seams = math.sin(9*a+5*b+3.5*coarse)
        chip = max(0,.78-abs(seams))**2
        return .50*coarse+.52*fine-.22*chip

    heights = [grain(fx*x/size,fy*y/size) for y in range(size) for x in range(size)]
    rng = random.Random(seed)
    rgb_rows, normal_rows = [], []
    for y in range(size):
        rgb_pixels, normal_pixels = bytearray(), bytearray()
        for x in range(size):
            h = heights[y*size+x]
            # Keep the stone and tile grain readable without a speckled finish.
            contrast = {'stone':27,'tile':23,'plaster':29,'wood':34}[profile]
            flecks = 1.5 if profile in ('stone','tile','plaster') else 2
            delta = h*contrast+rng.uniform(-flecks,flecks)
            rgb_pixels.extend(int(min(255,max(0,value+delta))) for value in base)
            dx = heights[y*size+(x+1)%size]-heights[y*size+(x-1)%size]
            dy = heights[((y+1)%size)*size+x]-heights[((y-1)%size)*size+x]
            n = Vector((-2.3*dx, 2.3*dy, 1)).normalized()
            normal_pixels.extend(round((value*.5+.5)*255) for value in n)
        rgb_rows.append(bytes(rgb_pixels))
        normal_rows.append(bytes(normal_pixels))

    def packed_image(label, rows, linear=False):
        def chunk(tag, data):
            return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
        png = b'\x89PNG\r\n\x1a\n'
        png += chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,2,0,0,0))
        png += chunk(b'IDAT',zlib.compress(b''.join(b'\0'+row for row in rows)))
        png += chunk(b'IEND',b'')
        image = bpy.data.images.new(label,width=size,height=size)
        image.filepath = label+'.png'
        image.pack(data=png,data_len=len(png))
        image.source='FILE'
        if linear:
            image.colorspace_settings.name='Non-Color'
        return image

    material = mat(name,tint,rough=.35 if profile=='stone' else .71)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = next(node for node in nodes if node.type=='BSDF_PRINCIPLED')
    color = nodes.new('ShaderNodeTexImage')
    color.image = packed_image(name+'_color',rgb_rows)
    links.new(color.outputs['Color'],shader.inputs['Base Color'])
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = packed_image(name+'_normal',normal_rows,linear=True)
    nmap = nodes.new('ShaderNodeNormalMap')
    nmap.inputs['Strength'].default_value = {'stone':.13,'tile':.12,'plaster':.12,'wood':.25}[profile]
    links.new(tex.outputs['Color'],nmap.inputs['Color'])
    links.new(nmap.outputs['Normal'],shader.inputs['Normal'])
    return material


def finish_forecourt():
    stone = textured_material('M_forecourt_stone','#aaa397','stone')
    wood = textured_material('M_gate_aged_timber','#a05237','wood')
    tile = textured_material('M_gate_weathered_tile','#898a81','tile')
    plaster = textured_material('M_gate_weathered_plaster','#c7ad8b','plaster')

    def dress(obj, material, scale, roof=False, timber=False, replace_slot=None):
        # Stone uses world projection so adjacent treads share the same grain.
        mesh = obj.data
        uv = mesh.uv_layers.active or mesh.uv_layers.new(name='Surface')
        world_projection = not (timber or roof)
        orientation = obj.matrix_world.to_3x3()
        for polygon in mesh.polygons:
            normal = orientation @ polygon.normal if world_projection else polygon.normal
            axis = 2 if roof else max(range(3),key=lambda i: abs(normal[i]))
            axes = ((1,2),(0,2),(0,1))[axis]
            for i in polygon.loop_indices:
                point = mesh.vertices[mesh.loops[i].vertex_index].co
                if world_projection:
                    point = obj.matrix_world @ point
                uv.data[i].uv = tuple(point[a]*scale for a in axes)
        if replace_slot is None:
            mesh.materials.clear()
            mesh.materials.append(material)
        else:
            mesh.materials[replace_slot] = material

    bpy.context.view_layer.update()
    for obj in bpy.context.scene.objects:
        if not obj.type=='MESH':
            continue
        if obj.name.startswith(('fenggan_', 'approach_outer_', 'gate_stone_skirt_', 'main_hall_approach_')) or obj.name=='gate_base':
            dress(obj,stone,.74)
        elif obj.name.startswith(('temple_terrace_gate_apron_flags', 'main_hall_court_')) and obj.name.endswith('_flags'):
            dress(obj,stone,.86)
        elif obj.name.startswith('gate_pier_'):
            dress(obj,plaster,.36)
        elif obj.name.startswith('approach_wall_'):
            dress(obj,plaster,.32,replace_slot=0)
        elif obj.name in ('gate_roof', 'main_hall_roof', 'main_hall_upper_roof'):
            dress(obj,tile,1.15,roof=True)
        elif obj.name.startswith(('gate_col','gate_dg_','gate_eave_plate','gate_lintel',
                                  'gate_architrave_', 'gate_leaf_board_',
                                  'main_hall_facade_wall_', 'main_hall_col',
                                  'main_hall_dg_', 'main_hall_upper_wall', 'main_hall_eave_plate')):
            if obj.name.startswith('main_hall_column_foot_'):
                continue
            dress(obj,wood,1.35,timber=True)
    rng = random.Random(934)
    # Keep the bridge deck, outside steps and all planted trunks clear.
    for index, (x,y,r) in enumerate((
        (25.7,-37.6,.68),(24.3,-36.8,.74),(26.1,-34.9,.49),
        (31.2,-36.8,.66),(32.3,-35.1,.91),(31.1,-33.0,.73),
        (22.9,-39.1,1.0),(24.7,-38.2,.47),(27.1,-39.1,.54),
        (31.2,-30.3,.60),(24.3,-33.0,.72),(25.2,-31.7,.47)
    )):
        if not planting_clear(x,y,.32):
            continue
        mesh = bpy.data.meshes.new(f'forecourt_rock_{index:02}')
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
        for v in bm.verts:
            v.co *= rng.uniform(.76,1.17)
            v.co.x *= r*1.32
            v.co.y *= r*.84
            v.co.z *= r*.68
        bm.to_mesh(mesh)
        bm.free()
        obj=_link(bpy.data.objects.new(mesh.name,mesh),None,(x,y,ground_height(x,y)+.12*r))
        to_col(obj,'石徑')
        bpy.context.view_layer.update()
        dress(obj,stone,1.5)


# ============================================================
# 6. 主場景（國清寺五軸，山門朝東，其餘院落依山錯落）
# ============================================================
# ============================================================
# 6b. 山門門內連廊（G4：門洞後一列朱柱灰瓦長廊，透視收進院內）
# ============================================================
def corridor_span(name, a, b, floor, layer='門內連廊'):
    """一段直廊：兩側朱柱、柱礎、額枋與雙坡灰瓦頂，沿 a→b 鋪設。"""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    if length < .05:
        return None
    g = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(g)
    g.location = ((ax + bx) / 2, (ay + by) / 2, floor)
    # 局部 +Y 對齊行進方向（與 add_walk 同一套角度約定）
    g.rotation_euler = (0, 0, math.atan2(-dx, dy))
    to_col(g, layer)

    half = 1.25          # 柱中線半距；石板路半寬約 .92，柱立於路外
    col_h = 1.95         # 柱高（含柱礎）
    bays = max(2, round(length / 1.55))
    for i in range(bays + 1):
        y = -length / 2 + length * i / bays
        for s in (-1, 1):
            cyl(f'{name}_col_{i}_{s}', .13, col_h, (s * half, y, col_h / 2),
                12, M_PILLAR, layer, parent=g)
            cyl(f'{name}_foot_{i}_{s}', .20, .17, (s * half, y, .085),
                12, M_STONE, layer, parent=g)
        box(f'{name}_beam_{i}', (2 * half + .30, .19, .22), (0, y, col_h + .12),
            material=M_WOOD, col_name=layer, parent=g)

    eave = col_h + .23
    rise = .48
    run = half + .42
    pitch = math.atan2(rise, run)
    slope = math.hypot(run, rise)
    for s in (-1, 1):
        box(f'{name}_roof_{s}', (slope, length + .34, .15),
            (s * run / 2, 0, eave + rise / 2), (0, s * pitch, 0),
            M_ROOF, layer, parent=g)
    box(f'{name}_ridge', (.17, length + .38, .20), (0, 0, eave + rise + .02),
        material=M_ROOF, col_name=layer, parent=g)
    return g


def build_gate_corridor(gate):
    """門內石板軸線上的長廊：門洞後先直段，再隨路轉向放生池。"""
    gx, gy, gz = gate.location
    turn = gate.rotation_euler.z
    inward = Vector((math.sin(turn), -math.cos(turn)))   # -forward，朝寺內
    start = (gx + inward.x * 1.75, gy + inward.y * 1.75)
    bend = (16.3, gy)
    end = (10.8, -23.8)
    corridor_span('gate_corridor_front', start, bend, gz + .55)
    corridor_span('gate_corridor_rear', bend, end, gz + .65)


def build_scene():
    wipe()
    make_materials()

    PADS.clear()
    PATH_TREADS.clear()
    sky()
    # 主光：偏南向照射正面（正面圖不再背光全黑）
    sun('sun', rot_deg=(46, 0, -62), power=2.8, angle=.18, color=(1,.84,.65))
    # 補光：從南側（相機方向）柔和補亮建築正面與柱樑
    sun('fill', rot_deg=(38, 0, 114), power=1.45, angle=.26, color=(1,.92,.80))

    # 建築落腳：以地形取樣高度為 g 原點（台基底面貼地）。
    # 延續原五軸佈局與各殿位置，各臺基隨坡重新找平。
    def settle(builder, name, bx, by, dx, dy, rot, **kw):
        x, y = bx + dx, by + dy
        angle=math.radians(rot)
        w,d=(kw['w']+.8,kw['d']+.8) if 'w' in kw else (kw['size']+.55,kw['size']+.55)
        ground=grade_pad(name,x,y,w,d,angle)
        g=builder(name,loc=(x,y,ground),**kw)
        g.rotation_euler=(0,0,angle)
        return g

    # ---- 放生池----
    pond_level=grade_pad('pond',0,-18,8.6,6.6)
    build_pond((0,-18,pond_level),r=4.0)

    # ---- 鐘樓 / 鼓樓（分列放生池兩側，錯位 + 微旋）----
    bell_tower = settle(build_pavilion, 'bell_tower', -9.0, -18.0, -1.0, 0.5, -6,
                        size=2.2, height=2.6, col_name='建築',single_roof=True)
    dress_bell_pavilion(bell_tower)
    settle(build_pavilion, 'drum_tower', 9.0, -16.0, 1.0, -0.5, 7, size=2.2, height=2.3, col_name='建築')

    # ---- 中正主軸（X≈0，由南向北依山遞高，間距拉開）----
    maitreya = settle(build_hall, 'maitreya',  0, -11,  0.6, -0.4, -4, w=5.0, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')
    settle(build_hall, 'yuhua',     0,  -2, -0.5,  0.5, 5, w=5.0, d=3.2, h_wall=2.3, h_eave=2.9, h_ridge=4.1, col_name='建築')
    main = settle(build_hall, 'main_hall', 0,   7,  0.0,  0.0,  0, w=9.0, d=6.0, h_wall=3.2, h_eave=4.2, h_ridge=6.0,
           col_name='建築', double_roof=True, n_cols=5, shrine_bay=True)
    settle(build_hall, 'yaoshi',    0,  16,  0.8,  0.6, -3, w=6.0, d=4.0, h_wall=2.6, h_eave=3.4, h_ridge=4.8, col_name='建築')
    settle(build_hall, 'guanyin',   0,  24, -0.6,  0.4, 4, w=6.0, d=4.0, h_wall=2.6, h_eave=3.4, h_ridge=4.8, col_name='建築')

    # ---- 西軸（X≈-17）----
    settle(build_hall, 'anyang',   -17, -13, -1.4,  0.6, -7, w=4.5, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')
    settle(build_hall, 'sansheng', -17,  -5,  0.8, -0.7,  6, w=4.5, d=3.2, h_wall=2.3, h_eave=2.9, h_ridge=4.1, col_name='建築')
    settle(build_hall, 'luohan',   -17,   3, -1.0,  0.7, -5, w=5.0, d=3.6, h_wall=2.4, h_eave=3.0, h_ridge=4.4, col_name='建築')
    library = settle(build_hall, 'library', -17,11,.6,.5,4,w=6.0,d=4.0,h_wall=2.8,
                     h_eave=3.6,h_ridge=5.2,n_cols=2,open_front=True,rear_window='back',col_name='建築')
    memorial = settle(build_hall,'memorial_hall',-14,20,0,0,0,w=4.8,d=3.3,
                      h_wall=2.55,h_eave=2.55,h_ridge=1.45,n_cols=2,open_front=True,rear_window='sides',col_name='建築')
    build_room_furnishings(library,6.0,4.0,library=True)
    build_room_furnishings(memorial,4.8,3.3,library=False)

    # ---- 東一軸（X≈+14）----
    settle(build_hall, 'juxian',    14, -9,  0.7,  0.6,  6, w=4.5, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')
    settle(build_hall, 'fangzhang', 14, -1, -0.7,  0.5, -5, w=5.0, d=3.6, h_wall=2.4, h_eave=3.0, h_ridge=4.4, col_name='建築')
    settle(build_pavilion, 'yingta', 14,  7,  0.8,  0.7,  4, size=2.4, height=3.4, col_name='建築')
    meditation = settle(build_hall,'meditation_hall',13,17,0,0,0,w=4.8,d=3.25,
                        h_wall=2.35,h_eave=2.35,h_ridge=1.32,n_cols=2,open_front=True,col_name='建築')
    bodhi_position = (16.65, 13.25)
    meditation_level = natural_height(16.15,11.70)+.035
    pave_terrace('temple_terrace_bodhi_seat',(15.12,17.26,10.85,12.59),meditation_level,5,4)
    build_bodhi_cushion(meditation_level)

    # ---- 東二軸（X≈+23）----
    settle(build_hall, 'like',   23, -7,  0.7, -0.7, -6, w=4.0, d=3.0, h_wall=2.0, h_eave=2.6, h_ridge=3.8, col_name='建築')
    settle(build_hall, 'dache',  23,  1, -0.8,  0.6,  5, w=4.5, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')
    settle(build_hall, 'xiuzhu', 23,  9,  0.9,  0.6, -4, w=4.5, d=3.2, h_wall=2.2, h_eave=2.8, h_ridge=4.0, col_name='建築')

    # ---- 山門（在東南側，朝東）----
    gate=settle(build_hall,'gate',22,-26,0,0,-87,w=6.0,d=2.6,h_wall=2.8,h_eave=3.0,h_ridge=2.1,col_name='建築',passage=True)
    build_gate_corridor(gate)
    gate_to_pond = build_forecourt(gate,pond_level,maitreya)
    hx,hy,hz=main.location
    court_level=hz-.025
    path_level=court_level-.035
    low_terrace=natural_height(4.7,-11)-.02
    mid_terrace=natural_height(4.6,-4.15)+.13
    pave_terrace('temple_terrace_lower',(3.48,6.5,-12.70,-9.5),low_terrace,4,6,retaining=True)
    pave_terrace('temple_terrace_middle',(3.25,6.65,-5.15,-3.03),mid_terrace,5,3,retaining=True)
    rear_level=natural_height(0,12.5)+.15
    upper_level=natural_height(0,21.1)+.15
    pave_terrace('temple_terrace_rear',(-7.5,8.0,10.55,14.1),rear_level,20,5,retaining=True)
    pave_terrace('temple_terrace_upper',(-7.35,8.0,19.35,21.92),upper_level,20,4,retaining=True)
    build_rear_gallery(rear_level)
    halfway=(rear_level+upper_level)/2
    pave_terrace('temple_terrace_rear_landing',(6.2,8.0,16.02,17.66),halfway,3,2)
    rear_steps = [
        (7.1,14.0,rear_level),(7.1,16.08,halfway-.02),
        (7.1,17.60,halfway-.02),(7.1,19.42,upper_level)
    ]
    add_walk('rear_terrace_steps',rear_steps,1.54)
    meditation_steps = [
        (7.79,13.33,rear_level),(11.8,13.33,natural_height(11.8,13.33)),
        (13,13.85,natural_height(13,13.85)),(13,15.03,meditation.location.z+.6)
    ]
    add_walk('meditation_hall_steps',meditation_steps,1.52)
    memorial_steps = [
        (-7.15,19.68,upper_level),(-7.86,19.53,upper_level-.06),
        (-9.7,19.14,natural_height(-9.7,19.14)),
        (-11.3,17.19,natural_height(-11.3,17.19)),(-14,16.20,natural_height(-14,16.20)),
        (-14,18.0,memorial.location.z+.6)
    ]
    add_walk('memorial_hall_steps',memorial_steps,1.52)
    # Follow the side of the lower halls, cross the court, then climb the front stairs.
    court = (7.95,.38,path_level)
    lower_approach = [
        (5.35,-14.75,pond_level+.31),(5.35,-12.65,low_terrace-.027),
        (5.35,-9.58,low_terrace-.027),(4.5,-5.1,mid_terrace-.027),
        (4.5,-3.08,mid_terrace-.027),(6.85,-3.08,mid_terrace+.95),
        (8.35,-2.1,mid_terrace+1.95),(8.17,-.45,path_level),court
    ]
    main_steps = [
        court,(6.75,.17,path_level),(5.08,.82,path_level),(2.25,1.55,path_level),
        (hx+.85,2.40,path_level),(hx+.85,hy-3.47,hz+.60)
    ]
    add_walk('main_hall_approach',lower_approach + main_steps[1:],1.85)
    build_main_hall_court(court_level)
    build_hall_lanterns(court_level)
    scatter_court_leaves(court_level)
    build_censer(hx,1.42,court_level)

    # Reuse the original court and stair meshes. Build the missing links around
    # the halls, and export the route bends from the same coordinates.
    routes = _link(bpy.data.objects.new('visitor_routes',None),None,(0,0,0))
    pond_stop = gate_to_pond[-1]
    rear = (7.1,13.33,rear_level)
    mark_visitor_route(routes,'gate','pond',gate_to_pond)
    mark_visitor_route(routes,'pond','court',[pond_stop] + lower_approach)
    mark_visitor_route(routes,'court','main',main_steps)
    mark_visitor_route(routes,'rear','meditation',[rear] + meditation_steps)
    mark_visitor_route(routes,'rear','upper',[rear] + rear_steps)
    mark_visitor_route(routes,'upper','memorial',[rear_steps[-1],(2.5,19.75,upper_level)] + memorial_steps)

    bell_path = [pond_stop,(4.6,-22.1,pond_level+.31),(-.55,-22.1,pond_level+.31),(-7.8,-22.1,natural_height(-7.8,-22.1)),
                 (-9.9,-20.0,natural_height(-9.9,-20.0))]
    rear_path = [court,(7.45,2.5,court_level),
                 (7.1,8.95,natural_height(7.1,8.95)),(7.1,10.68,rear_level),rear]
    library_path = [rear,(-8.0,13.33,rear_level),(-9.35,12.95,natural_height(-9.35,12.95)),
                    (-11.9,8.25,natural_height(-11.9,8.25)),(-16.4,8.0,natural_height(-16.4,8.0))]
    for start,end,points in (('pond','bell',bell_path),('court','rear',rear_path),('rear','library',library_path)):
        add_walk(f'visitor_path_{end}',points,1.55)
        mark_visitor_route(routes,start,end,points)

    terrain = build_terrain()
    build_landscape(bodhi_position)
    finish_forecourt()
    return terrain

# ============================================================
# 7. 渲染 + 導出
# ============================================================
PREVIEW_VIEWS = (
    ('aerial', (55, -74, 70), (8, -15, 4.6), 28.5),
    ('gate', (29.45, -26.52, 3.75), (22.9, -25.95, 3.32), 21),
    ('main_hall', (1.25, -9.4, 11.2), (0, 5.1, 11.1), 30),
    ('forecourt', (42, -32.2, 12.5), (25.0, -31.4, 2.3), 34),
    ('pond', (6.45, -23.45, 6.75), (0, -18, 4.27), 29),
)


def render_preview(out_dir, view):
    name, eye, target, lens = next(item for item in PREVIEW_VIEWS if item[0] == view)
    sc = bpy.context.scene
    cam(name, Vector(eye), Vector(target), lens=lens)
    path = os.path.join(out_dir, f'render_{view}.png')
    sc.render.filepath = path
    # Only the hall close-up opens a sightline through the foreground hall.
    foreground = bpy.data.objects['yuhua'].children_recursive if view == 'main_hall' else ()
    hidden = [obj for obj in foreground if not obj.hide_render]
    for obj in hidden:
        obj.hide_render = True
    try:
        bpy.ops.render.render(write_still=True)
    finally:
        for obj in hidden:
            obj.hide_render = False
    return path


def render_and_export(out_dir, selected_views=tuple(item[0] for item in PREVIEW_VIEWS)):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    set_engine(realtime=True)
    if hasattr(sc.eevee, 'taa_render_samples'):
        sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = 'AgX' if bpy.app.version >= (4, 0, 0) else 'Standard'
    if bpy.app.version >= (4, 0, 0):
        sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'

    glb_path = os.path.join(out_dir, 'temple.glb')
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', export_apply=True, export_lights=True)

    blend_path = os.path.join(out_dir, 'temple.blend')
    name, eye, target, lens = PREVIEW_VIEWS[0]
    cam(name, Vector(eye), Vector(target), lens=lens)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    outs = [render_preview(out_dir, view) for view in selected_views]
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
