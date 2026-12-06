"""Run only in Blender background mode with a validated local candidate job."""
import json
import math
from pathlib import Path
import sys


def run(job):
    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    for asset in job['assets']:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=asset['path'])
        imported = set(bpy.data.objects) - before
        if not imported or not any(o.type == 'MESH' for o in imported):
            raise RuntimeError('Missing mesh: ' + asset['entity'])
        anchor = bpy.data.objects.new(asset['entity'], None)
        scene.collection.objects.link(anchor)
        for o in imported:
            if o.type in ('CAMERA', 'LIGHT'):
                raise RuntimeError('Unexpected camera or light in asset')
            if o.parent not in imported:
                o.parent = anchor
        anchor.location = asset['location']
        anchor.rotation_euler = [math.radians(v) for v in asset['rotation']]
        anchor.scale = asset['scale']
    camera_data = bpy.data.cameras.new('BookCamera')
    camera = bpy.data.objects.new('BookCamera', camera_data)
    scene.collection.objects.link(camera)
    camera.location = job['camera']
    camera.rotation_euler = (Vector(job['target']) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera_data.lens = 40
    scene.camera = camera
    for name, loc, power, size, color in (
        ('Key', (4, -4, 6), 850, 5, (1, .86, .7)),
        ('Fill', (-4, -2, 4), 500, 4, (.72, .85, 1)),
        ('Rim', (0, 4, 5), 700, 3, (1, .9, .8))):
        light = bpy.data.lights.new(name, 'AREA')
        light.energy, light.size, light.color = power, size, color
        obj = bpy.data.objects.new(name, light)
        scene.collection.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = (Vector(job['target']) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    scene.world = bpy.data.worlds.new('BookWorld')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.12, .16, .22, 1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value = .35
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = job['resolution']
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = job['output']
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    run(json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8')))
