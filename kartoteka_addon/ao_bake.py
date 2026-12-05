import bpy
import glob
import json
import os
import tempfile
import bmesh
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

UV_NAME = "KRT_AO"
IMG_NAME = "KRT_AO_bake"
NODE_TAG = "krt_ao"
FOLIAGE = ('Leaves', 'Needles', 'Bark', 'Trunk', 'Branch')
# мягкая ткань (подушки, обивка) прижата к каркасу и запекается чёрной — затенение ей не нужно
SKIP = ('Glass', 'Curtain', 'Cloth', 'Fabric', 'Textile')
WHITE_UV = (0.995, 0.995)
RECV_ATTR = "krt_ao_recv"
IMG_KEY = "krt_ao_img"


def _mats(o):
    ms = [s.material for s in o.material_slots if s.material]
    for v in getattr(o.data, "gltf2_variant_mesh_data", ()):
        if v.material and v.material not in ms:
            ms.append(v.material)
    return ms


def _has(o, keys):
    return any(k in m.name for m in _mats(o) for k in keys)


def _bake_objects(context, s):
    sel = [o for o in context.selected_objects if o.type == 'MESH']
    objs = sel or [o for o in context.scene.objects if o.type == 'MESH' and o.visible_get()]
    return [o for o in objs if not _has(o, FOLIAGE) and not _has(o, ('Glass',))]


def _push_pull(v, mask):
    vals, masks = [v * mask], [mask.astype(np.float32)]
    while vals[-1].shape[0] > 1:
        pv, pm = vals[-1], masks[-1]
        h, w = pv.shape[0] // 2 * 2, pv.shape[1] // 2 * 2
        sv = pv[:h, :w].reshape(h // 2, 2, w // 2, 2).sum((1, 3))
        sm = pm[:h, :w].reshape(h // 2, 2, w // 2, 2).sum((1, 3))
        vals.append(sv)
        masks.append(sm)
    fill = np.where(masks[-1] > 0, vals[-1] / np.maximum(masks[-1], 1e-6), 1.0)
    for lv in range(len(vals) - 2, -1, -1):
        pv, pm = vals[lv], masks[lv]
        avg = np.where(pm > 0, pv / np.maximum(pm, 1e-6), 0)
        up = np.repeat(np.repeat(fill, 2, 0), 2, 1)
        up = np.pad(up, ((0, pv.shape[0] - up.shape[0]), (0, pv.shape[1] - up.shape[1])), mode='edge')
        fill = np.where(pm > 0, avg, up)
    return np.where(mask, v, fill)


def _escape_dirs(n=24):
    out = []
    for i in range(n):
        z = (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        t = i * 2.39996
        out.append(Vector((r * math.cos(t), r * math.sin(t), z)))
    return out


def _scene_bvh(context):
    verts, polys = [], []
    for o in context.scene.objects:
        # стекло не закрывает от неба: комнаты за остеклением видны снаружи и тоже запекаются
        if o.type != 'MESH' or not o.visible_get() or _has(o, FOLIAGE) or _has(o, ('Glass',)):
            continue
        M = o.matrix_world
        base = len(verts)
        verts += [M @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys, epsilon=0.0)


def _auto_receivers(o, bm, s, tree, dirs):
    names = [m.name if m else '' for m in o.data.materials]
    M = o.matrix_world
    N = M.to_3x3()
    seen, recv = set(), set()
    for f in bm.faces:
        if f.index in seen:
            continue
        part, stack = [], [f]
        seen.add(f.index)
        while stack:
            g = stack.pop()
            part.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        area = sum(g.calc_area() for g in part) * abs(M.determinant()) ** (2 / 3)
        for g in part:
            nm = names[g.material_index] if g.material_index < len(names) else ''
            if any(k in nm for k in SKIP):
                continue
            if area >= s.min_part or nm.startswith('tag_') or 'outside' in nm:
                recv.add(g.index)

    def escapes(c, nrm):
        q = nrm.to_track_quat('Z', 'Y')
        for d in dirs:
            w = q @ d
            if tree.ray_cast(c + nrm * 0.02 + w * 0.02, w, 300)[0] is None:
                return True
        return False

    outer = set()
    for i in recv:
        f = bm.faces[i]
        nm = names[f.material_index] if f.material_index < len(names) else ''
        c = M @ f.calc_center_median()
        nrm = (N @ f.normal).normalized()
        if 'outside' in nm or escapes(c, nrm) or escapes(c, -nrm):
            outer.add(i)
    grow = list(outer)
    while grow:
        nxt = []
        for i in grow:
            f = bm.faces[i]
            for e in f.edges:
                for h in e.link_faces:
                    j = h.index
                    if j in recv and j not in outer and h.normal.dot(f.normal) > 0.95:
                        outer.add(j)
                        nxt.append(j)
        grow = nxt
    return outer


PREVIEW_TAG = "krt_ao_preview"


def _principled_base(nt):
    p = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    return p.inputs.get('Base Color') if p else None


# AO из загруженного glTF: картинка, подключённая к входу Occlusion группы glTF Material Output
def _imported_ao(nt):
    for g in nt.nodes:
        if g.type != 'GROUP' or not g.node_tree or not g.node_tree.name.startswith("glTF"):
            continue
        sock = g.inputs.get("Occlusion")
        node = sock.links[0].from_node if sock and sock.is_linked else None
        for _ in range(4):
            if node is None or node.type == 'TEX_IMAGE':
                break
            src = next((i for i in node.inputs if i.is_linked), None)
            node = src.links[0].from_node if src else None
        if node is not None and node.type == 'TEX_IMAGE' and node.image:
            return node
    return None


def set_preview(on, only=False):
    for m in bpy.data.materials:
        if not m.use_nodes or not m.node_tree:
            continue
        nt = m.node_tree
        parked = next((n for n in nt.nodes if n.get(PREVIEW_TAG) and n.get("krt_src")), None)
        old = [n for n in nt.nodes if n.get(PREVIEW_TAG) and n.type == 'MIX']
        for mix in old:
            base = _principled_base(nt)
            a = mix.inputs[6]
            if base is not None:
                keep = parked.inputs[0] if parked and parked.inputs[0].is_linked else (a if a.is_linked else None)
                if keep is not None:
                    nt.links.new(keep.links[0].from_socket, base)
                elif mix.get("krt_col"):
                    for l in list(base.links):
                        nt.links.remove(l)
                    base.default_value = mix["krt_col"]
                else:
                    for l in list(base.links):
                        nt.links.remove(l)
                    base.default_value = a.default_value
            nt.nodes.remove(mix)
        if parked:
            nt.nodes.remove(parked)
        for n in [n for n in nt.nodes if n.get(PREVIEW_TAG) and n.type == 'SEPARATE_COLOR']:
            nt.nodes.remove(n)
        if not on:
            continue
        img = next((n for n in nt.nodes if n.get(NODE_TAG) and n.type == 'TEX_IMAGE'), None) or _imported_ao(nt)
        base = _principled_base(nt)
        if not img or base is None:
            continue
        mix = nt.nodes.new('ShaderNodeMix')
        mix[PREVIEW_TAG] = 1
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs[0].default_value = 1.0
        mix.location = (img.location.x + 250, img.location.y + 200)
        if base.is_linked:
            src = base.links[0].from_socket
            if only:
                r = nt.nodes.new('NodeReroute')
                r[PREVIEW_TAG] = 1
                r["krt_src"] = 1
                r.location = (mix.location.x - 100, mix.location.y + 120)
                nt.links.new(src, r.inputs[0])
            else:
                nt.links.new(src, mix.inputs[6])
        else:
            mix.inputs[6].default_value = base.default_value
            mix["krt_col"] = list(base.default_value)
        if only:
            if mix.inputs[6].is_linked:
                nt.links.remove(mix.inputs[6].links[0])
            mix.inputs[6].default_value = (1, 1, 1, 1)
        # затенение — красный канал: у загруженных glTF это общая текстура ORM (G — шероховатость, B — металл), цветом она красит материал
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        sep[PREVIEW_TAG] = 1
        sep.location = (mix.location.x - 180, mix.location.y - 60)
        nt.links.new(img.outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[0], mix.inputs[7])
        nt.links.new(mix.outputs[2], base)


def apply_preview(s):
    set_preview(s.preview or s.ao_only, s.ao_only)


def _preview_update(self, context):
    if self.preview and self.ao_only:
        self["ao_only"] = False
    apply_preview(self)


def _ao_only_update(self, context):
    if self.ao_only and self.preview:
        self["preview"] = False
    apply_preview(self)


@bpy.app.handlers.persistent
def _save_pre(*_):
    s = getattr(bpy.context.scene, "krt_ao", None)
    if s and (s.preview or s.ao_only):
        set_preview(False)


@bpy.app.handlers.persistent
def _save_post(*_):
    s = getattr(bpy.context.scene, "krt_ao", None)
    if s and (s.preview or s.ao_only):
        apply_preview(s)


# настройки запекания общие для всех файлов и сессий: хранятся в папке конфигурации Blender
SAVED = ("strength", "distance", "floor", "resolution", "min_part", "samples")
_loading = False


def _settings_path():
    return os.path.join(bpy.utils.user_resource('CONFIG'), "kartoteka_ao.json")


def _save_settings(self, context):
    if _loading:
        return
    try:
        os.makedirs(os.path.dirname(_settings_path()), exist_ok=True)
        with open(_settings_path(), "w") as f:
            json.dump({k: getattr(self, k) for k in SAVED}, f)
    except OSError:
        pass


def _load_settings(scene):
    global _loading
    s = getattr(scene, "krt_ao", None)
    if s is None or not os.path.exists(_settings_path()):
        return
    try:
        with open(_settings_path()) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    _loading = True
    try:
        for k in SAVED:
            if k in data:
                try:
                    setattr(s, k, data[k])
                except (TypeError, ValueError):
                    pass
    finally:
        _loading = False


@bpy.app.handlers.persistent
def _load_post(*_):
    for sc in bpy.data.scenes:
        _load_settings(sc)
        # предпросмотр не переживает сохранение файла (узлы снимаются перед записью) — кнопки выключены
        s = getattr(sc, "krt_ao", None)
        if s is not None:
            s["preview"] = False
            s["ao_only"] = False
    # до первой отрисовки: файл с потерянной развёрткой для рендера ронял Blender 4.4 уже при открытии в Material Preview
    for o in bpy.data.objects:
        if o.type == 'MESH':
            _uv_safe(o)
    _fix_normal_maps()


def _first_load():
    _load_post()
    return None


class KRT_AOSettings(bpy.types.PropertyGroup):
    preview: bpy.props.BoolProperty(name="Preview AO", default=False, update=_preview_update,
                                    description="Show baked AO in the viewport (multiplies Base Color); never saved or exported")
    ao_only: bpy.props.BoolProperty(name="AO Only", default=False, update=_ao_only_update,
                                    description="Show only the baked AO texture in the viewport; never saved or exported")
    strength: bpy.props.FloatProperty(update=_save_settings, name="Strength", default=2.5, min=0.5, max=6.0,
                                      description="How dark the corners get")
    distance: bpy.props.FloatProperty(update=_save_settings, name="Distance, m", default=2.5, min=0.2, max=20.0,
                                      description="How far nearby surfaces cast occlusion")
    floor: bpy.props.FloatProperty(update=_save_settings, name="Minimum", default=0.15, min=0.0, max=0.9,
                                   description="Darkest value, avoids black spots")
    resolution: bpy.props.EnumProperty(update=_save_settings, name="Resolution", default='4096',
                                       items=[('1024', "1024", ""), ('2048', "2048", ""), ('4096', "4096", "")])
    min_part: bpy.props.FloatProperty(update=_save_settings, name="Small parts up to, m²", default=0.3, min=0.0, max=10.0,
                                      description="Small separate parts get no occlusion but still occlude others")
    weld: bpy.props.BoolProperty(name="Weld", default=True, options={'HIDDEN'})
    samples: bpy.props.IntProperty(update=_save_settings, name="Samples", default=256, min=16, max=2048)
    own: bpy.props.BoolProperty(name="Own texture", default=False,
                                description="Bake the selected objects into their own AO texture: other baked objects are left as they are. Materials shared with other objects are copied")


class KRT_OT_ao_prepare(bpy.types.Operator):
    bl_idname = "object.krt_ao_prepare"
    bl_label = "Prepare"
    bl_description = "Find surfaces to bake on the selected objects (or the whole scene if nothing is selected) and select them in Edit Mode; adjust the selection by hand if needed"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        with _safe_viewport(context):
            return self._run(context)

    def _run(self, context):
        s = context.scene.krt_ao
        objs = _bake_objects(context, s)
        if not objs:
            self.report({'WARNING'}, "No suitable objects")
            return {'CANCELLED'}
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        tree = _scene_bvh(context)
        dirs = _escape_dirs()
        total = 0
        for o in objs:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.faces.ensure_lookup_table()
            recv = _auto_receivers(o, bm, s, tree, dirs)
            for f in bm.faces:
                f.select = f.index in recv
            bm.to_mesh(o.data)
            bm.free()
            total += len(recv)
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        context.view_layer.objects.active = objs[0]
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        self.report({'INFO'}, f"Selected faces: {total}. Adjust the selection and press Bake")
        return {'FINISHED'}


class _safe_viewport:
    """На время операции окна 3D в Solid: Material Preview пересчитывал тангенсы посреди смены развёрток и ронял Blender 4.4 (BKE_mesh_calc_loop_tangent_ex)."""

    def __init__(self, context):
        self.spaces = [(sp, sp.shading.type) for w in context.window_manager.windows for a in w.screen.areas if a.type == 'VIEW_3D'
                       for sp in a.spaces if sp.type == 'VIEW_3D' and sp.shading.type in ('MATERIAL', 'RENDERED')]

    def __enter__(self):
        for sp, _ in self.spaces:
            sp.shading.type = 'SOLID'

    def __exit__(self, *exc):
        for o in bpy.context.scene.objects:
            if o.type == 'MESH':
                _uv_safe(o)
        for sp, t in self.spaces:
            try:
                sp.shading.type = t
            except Exception:
                pass
        return False


def _uv_safe(o):
    # у меша всегда есть развёртка для рендера и она не слой затенения: без неё тангенсы карты нормалей брали пустое имя
    uvs = o.data.uv_layers
    base = [u for u in uvs if u.name != UV_NAME]
    if not base:
        return
    if not any(u.active_render for u in base):
        base[0].active_render = True
    if uvs.active is None:
        uvs.active = base[0]


def _fix_normal_maps():
    # Normal Map со ссылкой на несуществующую развёртку — пустое имя тангенсов; сбрасываем на развёртку по умолчанию
    names = {u.name for o in bpy.data.objects if o.type == 'MESH' for u in o.data.uv_layers}
    for m in bpy.data.materials:
        if m.use_nodes and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == 'NORMAL_MAP' and n.uv_map and n.uv_map not in names:
                    n.uv_map = ""


def _link_uv_explicit(objs):
    for o in objs:
        if not o.data.uv_layers:
            continue
        base = next((u.name for u in o.data.uv_layers if u.active_render), o.data.uv_layers[0].name)
        if base == UV_NAME:
            base = o.data.uv_layers[0].name
        for m in _mats(o):
            if not m.use_nodes:
                continue
            nt = m.node_tree
            for n in list(nt.nodes):
                if n.type == 'TEX_IMAGE' and not n.inputs['Vector'].is_linked:
                    u = nt.nodes.new('ShaderNodeUVMap')
                    u.uv_map = base
                    nt.links.new(u.outputs[0], n.inputs['Vector'])


def _clear(objs):
    for o in objs:
        uv = o.data.uv_layers.get(UV_NAME)
        if uv:
            o.data.uv_layers.remove(uv)
        if RECV_ATTR in o.data.attributes:
            o.data.attributes.remove(o.data.attributes[RECV_ATTR])
        for m in _mats(o):
            if not m.use_nodes:
                continue
            for n in [n for n in m.node_tree.nodes if n.get(NODE_TAG)]:
                m.node_tree.nodes.remove(n)


class KRT_OT_ao_bake(bpy.types.Operator):
    bl_idname = "object.krt_ao_bake"
    bl_label = "Bake"
    bl_description = "Bake soft corner occlusion of the selected objects (or the whole scene) into a separate texture (second UV, glTF occlusion). In Edit Mode the current face selection is used"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        with _safe_viewport(context):
            return self._run(context)

    def _run(self, context):
        s = context.scene.krt_ao
        res = int(s.resolution)
        from_selection = context.object is not None and context.object.mode == 'EDIT'
        if from_selection:
            objs = [o for o in context.objects_in_mode if o.type == 'MESH']
            bpy.ops.object.mode_set(mode='OBJECT')
        else:
            objs = _bake_objects(context, s)
        if not objs:
            self.report({'WARNING'}, "No suitable objects")
            return {'CANCELLED'}

        # сварить разрезанные по треугольникам меши: иначе каждый треугольник — свой остров развёртки и затенение идёт ступеньками по треугольникам; плоское затенение — как было
        # только крупные поверхности (стены, полы — tag_/outside): сварка остальных деталей ломала затенение мебели и рам
        weld_objs = [o for o in objs if s.weld and any(m and (m.name.startswith('tag_') or 'outside' in m.name) for m in o.data.materials)]
        for o in weld_objs:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            for f in bm.faces:
                f.smooth = False
            bm.to_mesh(o.data)
            bm.free()
            if "custom_normal" in o.data.attributes:
                o.data.attributes.remove(o.data.attributes["custom_normal"])
            elif getattr(o.data, "has_custom_normals", False):
                try:
                    o.data.free_normals_split()
                except Exception:
                    pass
        recv_by = {}
        if not from_selection:
            tree = _scene_bvh(context)
            dirs = _escape_dirs()
        for o in objs:
            if from_selection:
                recv_by[o.name] = {p.index for p in o.data.polygons if p.select}
            else:
                bm = bmesh.new()
                bm.from_mesh(o.data)
                bm.faces.ensure_lookup_table()
                recv_by[o.name] = _auto_receivers(o, bm, s, tree, dirs)
                bm.free()

        # общий атлас или своя текстура выделенных; запечённые раньше в ту же текстуру пекутся заново вместе с новыми
        img_name = IMG_NAME
        if s.own:
            groups = {o.get(IMG_KEY) for o in objs}
            g = next(iter(groups)) if len(groups) == 1 else None
            img_name = g if g and g != IMG_NAME else (IMG_NAME + "_" + objs[0].name)[:63]
            for o in objs:
                for slot in o.material_slots:
                    m = slot.material
                    if m and any(x not in objs and x.type == 'MESH' and m in _mats(x) for x in context.scene.objects):
                        slot.material = m.copy()
        prior = [o for o in context.scene.objects if o.type == 'MESH' and o not in objs and o.visible_get()
                 and o.data.uv_layers.get(UV_NAME) and o.get(IMG_KEY, IMG_NAME) == img_name]
        for o in prior:
            if RECV_ATTR in o.data.attributes:
                vals = [False] * len(o.data.polygons)
                o.data.attributes[RECV_ATTR].data.foreach_get("value", vals)
                recv_by[o.name] = {i for i, v in enumerate(vals) if v}
            else:
                # запечённые версиями до 1.2.11: запечённые грани — те, что не в белом углу атласа
                uvd = o.data.uv_layers[UV_NAME].data
                recv_by[o.name] = {p.index for p in o.data.polygons
                                   if any(abs(uvd[li].uv.x - WHITE_UV[0]) > 1e-3 or abs(uvd[li].uv.y - WHITE_UV[1]) > 1e-3 for li in p.loop_indices)}
        prior = [o for o in prior if recv_by[o.name]]
        objs = objs + prior

        prev = s.preview or s.ao_only
        if prev:
            set_preview(False)
        _link_uv_explicit(objs)
        _clear(objs)
        users = {m for o in objs for m in _mats(o)}
        others = [o for o in context.scene.objects if o.type == 'MESH' and o not in objs and any(m in users for m in _mats(o))]
        _clear(others)

        for o in objs + others:
            # без своей развёртки слой затенения стал бы первым (TEXCOORD_0), а glTF читает затенение из второго:
            # движок брал бы угол атласа и деталь выходила тёмной (балконы ЖК)
            if len(o.data.uv_layers) == 0:
                o.data.uv_layers.new(name="UVMap")
            base_render = next((u for u in o.data.uv_layers if u.active_render), None)
            uv = o.data.uv_layers.new(name=UV_NAME)
            if base_render:
                base_render.active_render = True
            o.data.uv_layers.active = uv
        for o in others:
            for loop_uv in o.data.uv_layers[UV_NAME].data:
                loop_uv.uv = WHITE_UV

        for o in objs:
            for p in o.data.polygons:
                p.select = p.index in recv_by[o.name]
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        context.view_layer.objects.active = objs[0]
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.002, area_weight=0.0, scale_to_bounds=False, correct_aspect=True)
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(margin=0.0015, rotate=True, shape_method='CONCAVE', margin_method='FRACTION')
        bpy.ops.object.mode_set(mode='OBJECT')
        for o in objs:
            recv = recv_by[o.name]
            o[IMG_KEY] = img_name
            attr = o.data.attributes.new(RECV_ATTR, 'BOOLEAN', 'FACE')
            attr.data.foreach_set("value", [p.index in recv for p in o.data.polygons])
            uvd = o.data.uv_layers[UV_NAME].data
            for p in o.data.polygons:
                for li in p.loop_indices:
                    if p.index in recv:
                        u = uvd[li].uv
                        uvd[li].uv = (u.x * 0.98, u.y * 0.98)
                    else:
                        uvd[li].uv = WHITE_UV

        img = bpy.data.images.get(img_name)
        if img and (img.size[0] != res):
            bpy.data.images.remove(img)
            img = None
        img = img or bpy.data.images.new(img_name, res, res, alpha=False)
        for m in users:
            if not m.use_nodes:
                m.use_nodes = True
            n = m.node_tree.nodes.new('ShaderNodeTexImage')
            n[NODE_TAG] = 1
            n.image = img
            n.location = (-900, -600)
            m.node_tree.nodes.active = n

        sc = context.scene
        keep = (sc.render.engine, sc.cycles.samples, sc.cycles.device, sc.render.bake.margin,
                sc.world.light_settings.distance if sc.world else None)
        hidden = []
        for o in context.scene.objects:
            if o.type == 'MESH' and not o.hide_render and (_has(o, ('Glass',)) or _has(o, FOLIAGE)):
                o.hide_render = True
                hidden.append(o)
        try:
            sc.render.engine = 'CYCLES'
            try:
                prefs = context.preferences.addons['cycles'].preferences
                # видеокарта, уже выбранная в настройках Blender, не перебирается: перебор бэкендов ронял Blender на части Windows-машин
                if prefs.compute_device_type != 'NONE' and any(d.use and d.type != 'CPU' for d in prefs.devices):
                    sc.cycles.device = 'GPU'
                    raise StopIteration
                for t in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
                    try:
                        prefs.compute_device_type = t
                        prefs.get_devices()
                        if any(d.type == t for d in prefs.devices):
                            for d in prefs.devices:
                                d.use = d.type == t
                            sc.cycles.device = 'GPU'
                            break
                    except TypeError:
                        continue
            except (Exception, StopIteration):
                pass
            sc.cycles.samples = s.samples
            if not sc.world:
                sc.world = bpy.data.worlds.new("World")
            sc.world.light_settings.distance = s.distance
            sc.render.bake.margin = 16
            sc.render.bake.use_clear = True

            def bake():
                bpy.ops.object.bake(type='AO', uv_layer=UV_NAME)
                return np.array(img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0].copy()

            def flip():
                bpy.ops.object.mode_set(mode='EDIT')
                bpy.ops.mesh.select_all(action='SELECT')
                bpy.ops.mesh.flip_normals()
                bpy.ops.object.mode_set(mode='OBJECT')

            a = bake()
            flip()
            try:
                b = bake()
            finally:
                flip()
        finally:
            for o in hidden:
                o.hide_render = False
            sc.render.engine, sc.cycles.samples, sc.cycles.device, sc.render.bake.margin = keep[:4]
            if keep[4] is not None:
                sc.world.light_settings.distance = keep[4]

        v = np.maximum(a, b)
        # пустое место атласа заполняем цветом ближайших островов (push-pull): ни чёрный, ни белый фон не затекает в края полосами
        v = _push_pull(v, ~((a <= 0) & (b <= 0)))
        k = np.array([1, 2, 1], dtype=np.float32) / 4
        v = np.apply_along_axis(lambda r: np.convolve(r, k, mode='same'), 0, v)
        v = np.apply_along_axis(lambda r: np.convolve(r, k, mode='same'), 1, v)
        v = np.clip(v, 0, 1) ** s.strength
        v = s.floor + (1 - s.floor) * v
        c = int(res * 0.985)
        v[c:, c:] = 1.0
        px = np.ones((res, res, 4), dtype=np.float32)
        px[:, :, 0] = px[:, :, 1] = px[:, :, 2] = v
        img.pixels.foreach_set(px.ravel())
        img.pack()

        grp = bpy.data.node_groups.get("glTF Material Output")
        if not grp:
            grp = bpy.data.node_groups.new("glTF Material Output", 'ShaderNodeTree')
            grp.interface.new_socket("Occlusion", in_out='INPUT', socket_type='NodeSocketFloat')
        for m in users:
            nt = m.node_tree
            n = next(x for x in nt.nodes if x.get(NODE_TAG) and x.type == 'TEX_IMAGE')
            uvn = nt.nodes.new('ShaderNodeUVMap')
            uvn[NODE_TAG] = 1
            uvn.uv_map = UV_NAME
            uvn.location = (-1100, -600)
            nt.links.new(uvn.outputs[0], n.inputs['Vector'])
            sep = nt.nodes.new('ShaderNodeSeparateColor')
            sep[NODE_TAG] = 1
            sep.location = (-650, -600)
            nt.links.new(n.outputs[0], sep.inputs[0])
            for x in [x for x in nt.nodes if x.type == 'GROUP' and x.node_tree and x.node_tree.name.startswith("glTF Material Output")]:
                nt.nodes.remove(x)
            g = nt.nodes.new('ShaderNodeGroup')
            g[NODE_TAG] = 1
            g.node_tree = grp
            g.location = (-450, -600)
            nt.links.new(sep.outputs[0], g.inputs["Occlusion"])

        if prev:
            apply_preview(s)
        self.report({'INFO'}, f"AO baked into {img_name}: {res}px, {len(objs)} objects" + (f" (incl. {len(prior)} baked before)" if prior else ""))
        return {'FINISHED'}


class KRT_OT_ao_reset(bpy.types.Operator):
    bl_idname = "object.krt_ao_reset"
    bl_label = "Reset Bake AO Settings"
    bl_description = "Return the Bake AO settings (strength, distance, samples, resolution…) to their defaults"

    def execute(self, context):
        for sc in bpy.data.scenes:
            for k in SAVED:
                sc.krt_ao.property_unset(k)
        try:
            os.remove(_settings_path())
        except OSError:
            pass
        return {'FINISHED'}


def _crash_reports():
    dirs = {tempfile.gettempdir(), bpy.context.preferences.filepaths.temporary_directory or tempfile.gettempdir()}
    files = [f for d in dirs for f in glob.glob(os.path.join(d, "*.crash.txt"))]
    return sorted(files, key=os.path.getmtime, reverse=True)


class KRT_OT_crash_report(bpy.types.Operator):
    bl_idname = "wm.krt_crash_report"
    bl_label = "Open Crash Report"
    bl_description = "Open the latest Blender crash report (blender.crash.txt) to send it to the developers"

    def execute(self, context):
        files = _crash_reports()
        if not files:
            self.report({'INFO'}, f"No crash reports in {tempfile.gettempdir()}")
            return {'CANCELLED'}
        bpy.ops.wm.path_open(filepath=files[0])
        self.report({'INFO'}, files[0])
        return {'FINISHED'}


class KRT_OT_ao_clear(bpy.types.Operator):
    bl_idname = "object.krt_ao_clear"
    bl_label = "Clear AO"
    bl_description = "Remove the baked AO from the selected objects (or from the whole scene if nothing is selected)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        with _safe_viewport(context):
            return self._run(context)

    def _run(self, context):
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        s = context.scene.krt_ao
        prev = s.preview or s.ao_only
        if prev:
            set_preview(False)
        meshes = [o for o in context.scene.objects if o.type == 'MESH']
        sel = [o for o in context.selected_objects if o.type == 'MESH']
        objs = sel or meshes
        kept = [o for o in meshes if o not in objs and o.data.uv_layers.get(UV_NAME)]
        busy = {m for o in kept for m in _mats(o)}
        for o in objs:
            uv = o.data.uv_layers.get(UV_NAME)
            if uv and busy.intersection(_mats(o)):
                # материал общий с запечённым объектом: развёртка в белый угол атласа, иначе он темнеет
                for l in uv.data:
                    l.uv = WHITE_UV
            elif uv:
                o.data.uv_layers.remove(uv)
            if RECV_ATTR in o.data.attributes:
                o.data.attributes.remove(o.data.attributes[RECV_ATTR])
            if IMG_KEY in o:
                del o[IMG_KEY]
        # узлы затенения в материале остаются, пока им пользуется другой запечённый объект
        for m in {m for o in objs for m in _mats(o)} - busy:
            if m.use_nodes:
                for n in [n for n in m.node_tree.nodes if n.get(NODE_TAG)]:
                    m.node_tree.nodes.remove(n)
        used = {o.get(IMG_KEY, IMG_NAME) for o in kept}
        for img in [i for i in bpy.data.images if i.name.startswith(IMG_NAME) and i.name not in used]:
            bpy.data.images.remove(img)
        if prev:
            apply_preview(s)
        self.report({'INFO'}, f"AO cleared: {len(objs)} objects" + (f", kept on {len(kept)}" if kept else ""))
        return {'FINISHED'}


class KRT_OT_ao_export(bpy.types.Operator):
    bl_idname = "export_scene.krt_ao_glb"
    bl_label = "Export GLB"
    bl_description = "Export GLB with baked AO; modifiers are always applied"
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default="*.glb", options={'HIDDEN'})

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = bpy.path.ensure_ext(bpy.path.abspath("//") + (bpy.path.display_name_from_filepath(bpy.data.filepath) or "model"), ".glb")
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        path = bpy.path.ensure_ext(self.filepath, ".glb")
        sa = context.scene.krt_ao
        prev = sa.preview or sa.ao_only
        if prev:
            set_preview(False)
        try:
            bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_image_format='AUTO',
                                      export_extras=True, export_attributes=True, export_apply=True)
        finally:
            if prev:
                apply_preview(sa)
        self.report({'INFO'}, f"Saved: {path}")
        return {'FINISHED'}


class VIEW3D_PT_kartoteka_ao(bpy.types.Panel):
    bl_label = "Bake AO"
    bl_idname = "VIEW3D_PT_kartoteka_ao"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Kartoteka"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = context.scene.krt_ao
        col = self.layout.column(align=True)
        col.prop(s, "strength")
        col.prop(s, "distance")
        col.prop(s, "floor")
        col.prop(s, "min_part")
        col.prop(s, "samples")
        col.prop(s, "resolution")
        col.prop(s, "own")
        row = self.layout.row(align=True)
        row.prop(s, "preview", toggle=True, icon='HIDE_OFF')
        row.prop(s, "ao_only", toggle=True, icon='IMAGE_ALPHA')
        col = self.layout.column(align=True)
        col.operator(KRT_OT_ao_prepare.bl_idname, icon='RESTRICT_SELECT_OFF')
        col.operator(KRT_OT_ao_bake.bl_idname, icon='RENDER_STILL')
        col.operator(KRT_OT_ao_clear.bl_idname, icon='TRASH')


class VIEW3D_PT_kartoteka_ao_export(bpy.types.Panel):
    bl_label = "Kartoteka Export"
    bl_idname = "VIEW3D_PT_kartoteka_export"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Kartoteka"
    bl_order = 102

    def draw(self, context):
        self.layout.operator(KRT_OT_ao_export.bl_idname, icon='EXPORT')


classes = (KRT_AOSettings, KRT_OT_ao_reset, KRT_OT_crash_report, KRT_OT_ao_prepare, KRT_OT_ao_bake, KRT_OT_ao_clear, KRT_OT_ao_export, VIEW3D_PT_kartoteka_ao_export, VIEW3D_PT_kartoteka_ao)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.krt_ao = bpy.props.PointerProperty(type=KRT_AOSettings)
    bpy.app.handlers.save_pre.append(_save_pre)
    bpy.app.handlers.save_post.append(_save_post)
    bpy.app.handlers.load_post.append(_load_post)
    bpy.app.timers.register(_first_load, first_interval=0.5)


def unregister():
    for h, f in ((bpy.app.handlers.save_pre, _save_pre), (bpy.app.handlers.save_post, _save_post), (bpy.app.handlers.load_post, _load_post)):
        if f in h:
            h.remove(f)
    del bpy.types.Scene.krt_ao
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
