import bpy

RU = {
    "Previews & Icons": "Превью и иконки",
    "Quick object preview": "Быстрое превью объекта",
    "Create Preview 1:1": "Создать превью 1:1",
    "Create Form Icon 3:4": "Создать иконку формы 3:4",
    "Create Preview": "Создать превью",
    "Create Icon": "Создать иконку",
    "Render an icon of the selected object (one render per ViewLayer)": "Рендер иконки выделенного объекта (один рендер на ViewLayer)",
    "Save Path": "Путь сохранения",
    "Choose Path": "Выбрать путь",
    "Choose Save Path": "Выбрать путь сохранения",
    "Choose the folder for saved renders": "Выбрать папку для рендеров",
    "Folder for saved renders": "Папка для сохранения рендеров",
    "Render Settings": "Настройки рендера",
    "Render Engine": "Движок рендера",
    "Choose the render engine": "Выберите движок рендера",
    "Engine": "Движок",
    "Camera": "Камера",
    "Camera Position": "Позиция камеры",
    "Camera position relative to the object": "Положение камеры относительно объекта",
    "Wide Shot": "Общий план",
    "Wide shot camera": "Камера общего плана",
    "Left": "Слева",
    "Camera on the left": "Камера слева",
    "Right": "Справа",
    "Camera on the right": "Камера справа",
    "Distance": "Дистанция",
    "Camera Distance": "Дистанция камеры",
    "Camera distance": "Дистанция камеры",
    "Skybox Settings": "Настройки Skybox",
    "Choose an HDRI from the assets folder": "Выберите HDRI из папки assets",
    "Rotation": "Поворот",
    "HDRI rotation around Z": "Поворот HDRI по Z",
    "Compositing Settings": "Настройки Compositing",
    "Blur": "Размытие",
    "Background blur": "Размытие заднего фона",

    "Morph: Stretch by Size": "Морфинг: растяжение по размерам",
    "Morph points": "Морфинг точек",
    "Calculate Start Box": "Рассчитать стартовый бокс",
    "Calculate Start Box in OBJECT mode": "Рассчитать стартовый бокс в режиме объекта",
    "Calculate Multiplier": "Рассчитать множитель",
    "Direction": "Направление",
    "Choose Pivot Direction": "Выберите направление пивота",
    "Full Width": "Вся ширина",
    "Proportional": "Пропорционально",

    "Custom Properties": "Свойства Картотеки",
    "Add Custom Properties": "Добавить свойства",
    "Add custom axis and limits properties to the selected object": "Добавить свойства осей и ограничений выделенному объекту",

    "Fast Apply": "Быстрое применение",
    "All Transforms -> Unlink -> Merge By Distance": "Все трансформации → Unlink → Merge By Distance",
    "Merge By Distance after applying transforms (removes duplicate vertices)": "Merge By Distance после применения трансформаций (убирает дубли вершин)",
    "Place Pivot": "Поставить пивот",
    "Add Modifiers": "Добавить модификаторы",
    "Decimate Collapse, Decimate Planar, Weighted Normals": "Decimate Collapse, Decimate Planar, Weighted Normals",
    "Create New Group": "Создать группу",
    "Create a group of objects": "Создать группу объектов",
    "New Group": "Новая группа",

    "Materials on the Objects": "Материалы на объектах",
    "Split by Materials": "Разделить по материалам",
    "Split selected meshes into separate objects by material slot": "Разделить выделенные меши на объекты по слотам материалов",
    "Rename for Tag": "Переименовать под тег",
    "Rename Material": "Переименовать материал",
    "Rename the single material of selected objects to a fixed tag": "Переименовать единственный материал выделенных объектов в заданный тег",
    "UV Scale 1m": "UV 1 м",
    "Scale active UV map to match the standard 1 m² texture tile reference": "Масштабировать активную UV под эталон 1 м² текстуры",
    "UV 1m World": "UV 1 м по миру",
    "Project UVs in world space at the 1 m² reference: walls go horizontal along the wall and straight up, floors and roofs by X/Y": "Проекция UV в мировых координатах по эталону 1 м²: стены — по горизонтали вдоль стены и строго вверх, полы и крыши — по X/Y",

    "Quest Check": "Проверка для Quest",
    "Statistics": "Статистика",
    "Same material, separate objects": "Один материал, разные объекты",
    "Not power of two": "Не степень двойки",
    "not compressed on Quest": "не сжимаются на Quest",
    "Merge": "Объединить",
    "Merge by Material": "Объединить по материалу",
    "Merge All by Material": "Объединить всё по материалам",
    "Join mesh objects that use the same single material into one object per material — fewer draw calls on Quest": "Объединить меши с одним и тем же материалом в один объект на материал — меньше draw calls на Quest",
    "Select": "Выделить",
    "Select objects that use this material (or this image when an image is given)": "Выделить объекты с этим материалом (или с этим изображением)",
    "Resize to Power of Two": "Привести к степени двойки",
    "Resize the image to power-of-two sides so it gets compressed on Quest. UVs and tiling stay the same; the result is packed into the .blend": "Привести стороны изображения к степени двойки, чтобы оно сжималось на Quest. UV и тайлинг не меняются, результат упаковывается в .blend",
    "Resize All to Nearest": "Привести все к ближайшей",
    "Resize every non power-of-two image used by the selected objects to the nearest power of two": "Привести все изображения выделенных объектов к ближайшей степени двойки",
    "Width": "Ширина",
    "Height": "Высота",
    "Nothing selected": "Ничего не выделено",
    "Object Mode only": "Только в режиме объекта",
    "Show Viewport Statistics Overlay": "Показать статистику во вьюпорте",
    "Only this material (empty — all)": "Только этот материал (пусто — все)",

    "Bake AO": "Запекание AO",
    "Prepare": "Подготовить",
    "Find surfaces to bake on the selected objects (or the whole scene if nothing is selected) and select them in Edit Mode; adjust the selection by hand if needed": "Найти поверхности для затенения на выделенных объектах (или во всей сцене, если ничего не выделено) и выделить их в режиме редактирования; выделение можно поправить вручную",
    "Bake": "Запечь",
    "Bake soft corner occlusion of the selected objects (or the whole scene) into a separate texture (second UV, glTF occlusion). In Edit Mode the current face selection is used": "Запечь мягкое затенение в углах выделенных объектов (или всей сцены) в отдельную текстуру (второй UV, glTF occlusion). В режиме редактирования берётся текущее выделение граней",
    "Clear AO": "Убрать AO",
    "Remove the baked AO UV map and nodes": "Удалить UV и ноды запечённого затенения",
    "Strength": "Сила",
    "How dark the corners get": "Насколько темнеют углы",
    "Distance, m": "Дальность, м",
    "How far nearby surfaces cast occlusion": "На каком расстоянии соседние поверхности затеняют",
    "Minimum": "Минимум",
    "Darkest value, avoids black spots": "Самое тёмное значение, без чёрных провалов",
    "Small parts up to, m²": "Детали до, м²",
    "Small separate parts get no occlusion but still occlude others": "Мелкие отдельные куски не затеняются, но сами затеняют другие",
    "Samples": "Сэмплы",
    "Resolution": "Разрешение",
    "Preview AO": "Превью AO",
    "Show baked AO in the viewport (multiplies Base Color); never saved or exported": "Показать запечённое затенение во вьюпорте (домножает Base Color); не сохраняется и не экспортируется",
    "AO Only": "Только AO",
    "Show only the baked AO texture in the viewport; never saved or exported": "Показать во вьюпорте только текстуру затенения; не сохраняется и не экспортируется",
    "Kartoteka Export": "Экспорт Картотеки",
    "Export GLB": "Экспорт GLB",
    "Export GLB with baked AO; modifiers are always applied": "Экспорт GLB с запечённым затенением; модификаторы применяются всегда",
}

GENERIC = {"Select", "Width", "Height", "Merge", "Left", "Right", "Rotation", "Distance", "Engine", "Camera",
           "Export", "Strength", "Resolution", "Samples", "Blur", "Direction", "Minimum", "Statistics", "Bake",
           "Proportional", "Custom Properties", "Full Width"}


def _pairs(d):
    out = {("*", k): v for k, v in d.items() if k not in GENERIC}
    out.update({("Operator", k): v for k, v in d.items() if k not in GENERIC})
    return out


def _lang(code):
    if code == 'RU':
        return RU
    from . import i18n_data
    return dict(zip(i18n_data.KEYS, i18n_data.L[code.lower()]))


def _dict(mode):
    from . import i18n_data
    if mode == 'EN':
        return {}
    if mode != 'AUTO':
        d = _pairs(_lang(mode))
        return {loc: d for loc in set(bpy.app.translations.locales) | {"en_US"}}
    out = {"ru_RU": _pairs(RU)}
    for code, locs in i18n_data.LOCALES.items():
        d = _pairs(_lang(code.upper()))
        for loc in locs:
            out[loc] = d
    return out


def _mode():
    a = bpy.context.preferences.addons.get(__package__)
    return getattr(a.preferences, "language", 'AUTO') if a and a.preferences else 'AUTO'


def apply(mode=None):
    try:
        bpy.app.translations.unregister(__package__)
    except Exception:
        pass
    d = _dict(mode or _mode())
    if d:
        bpy.app.translations.register(__package__, d)
    for w in bpy.context.window_manager.windows:
        for area in w.screen.areas:
            area.tag_redraw()


def register():
    apply()


def unregister():
    try:
        bpy.app.translations.unregister(__package__)
    except Exception:
        pass
