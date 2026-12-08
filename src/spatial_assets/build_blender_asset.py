"""Fixed Blender worker. The model supplies data, never executable Blender code."""
import json
from math import radians
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


def add_part(spec, root, y_up=False, texture_file=None):
    operators = {
        'box': bpy.ops.mesh.primitive_cube_add,
        'sphere': bpy.ops.mesh.primitive_uv_sphere_add,
        'cylinder': bpy.ops.mesh.primitive_cylinder_add,
        'cone': bpy.ops.mesh.primitive_cone_add,
        'torus': bpy.ops.mesh.primitive_torus_add,
    }
    operators[spec['shape']]()
    obj = bpy.context.object
    obj.name = spec['name']
    width, second, third = spec['size']
    obj.dimensions = (width, third, second) if y_up else spec['size']
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.parent = root
    if y_up:
        x, y, z = spec['position']
        obj.location = (x, -z, y)
        rx, ry, rz = (radians(angle) for angle in spec['rotation_deg'])
        obj.rotation_euler = (Matrix.Rotation(rx, 3, 'X') @ Matrix.Rotation(ry, 3, 'Z')
                              @ Matrix.Rotation(-rz, 3, 'Y')).to_euler()
        if spec['shape'] != 'box':
            for polygon in obj.data.polygons:
                polygon.use_smooth = len(polygon.vertices) <= 4
    else:
        obj.location = spec['position']
        obj.rotation_euler = [radians(angle) for angle in spec['rotation_deg']]
    material = bpy.data.materials.new(f"{obj.name}_material")
    channels = [int(spec['color'][i:i+2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    material.diffuse_color = (*linear, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = material.diffuse_color
    shader.inputs['Roughness'].default_value = spec['roughness']
    if texture_file:
        if not obj.data.uv_layers.active:raise ValueError('TEXTURED_PART_HAS_NO_UV')
        image=bpy.data.images.load(str(texture_file),check_existing=True)
        image.colorspace_settings.name='sRGB';image.pack()
        node=material.node_tree.nodes.new('ShaderNodeTexImage');node.image=image;node.extension='REPEAT'
        material.node_tree.links.new(node.outputs['Color'],shader.inputs['Base Color'])
        material.diffuse_color=(1,1,1,1);shader.inputs['Base Color'].default_value=(1,1,1,1)
    obj.data.materials.append(material)
    return obj


def add_clip(spec, obj):
    location = obj.location.copy()
    rotation = obj.rotation_euler.copy()
    animation = obj.animation_data_create()
    action = bpy.data.actions.new(spec['name'])
    animation.action = action
    for key in spec['keys']:
        obj.location = location + Vector(key['position_offset'])
        obj.rotation_euler = [base + radians(angle) for base, angle in zip(rotation, key['rotation_deg'])]
        for property_name in ('location', 'rotation_euler'):
            obj.keyframe_insert(data_path=property_name, frame=key['frame'])
    animation.action = None
    obj.location, obj.rotation_euler = location, rotation
    track = animation.nla_tracks.new()
    track.name = spec['name']
    track.strips.new(spec['name'], spec['keys'][0]['frame'], action)
    track.mute = True


def main(recipe_file, y_up=False):
    recipe = json.loads(recipe_file.read_text(encoding='utf-8'))
    bpy.context.scene.render.fps = 24
    bpy.context.scene.render.fps_base = 1
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    root = bpy.data.objects.new('asset_root', None)
    bpy.context.collection.objects.link(root)
    objects = {'asset_root': root}
    texture_manifest=recipe_file.with_name('textures.json')
    textures=json.loads(texture_manifest.read_text(encoding='utf-8')) if texture_manifest.exists() else {}
    for part in recipe['parts']:
        tex=(recipe_file.parent/textures[part['name']]).resolve() if part['name'] in textures else None
        if tex and (not tex.is_relative_to(recipe_file.parent.resolve()) or not tex.is_file()):raise ValueError('TEXTURE_PATH_INVALID')
        obj = add_part(part, root, y_up,tex)
        objects[obj.name] = obj
    for clip in recipe['clips']:
        add_clip(clip, objects[clip['target']])
    bpy.ops.wm.save_as_mainfile(filepath=str(recipe_file.with_name('model.blend')))
    bpy.ops.export_scene.gltf(
        filepath=str(recipe_file.with_name('model.glb')), export_format='GLB',
        export_animation_mode='NLA_TRACKS', export_frame_range=False,
    )


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--') + 1]), '--y-up' in sys.argv[sys.argv.index('--') + 2:])
