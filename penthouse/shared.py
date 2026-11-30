"""What film.py and walk.py both need: build the scene once, slim it for animation, render frames resumably."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def options(argv):
    """--key value and --flag pairs as a dict."""
    opts, i = {}, 0
    while i < len(argv):
        key = argv[i].lstrip("-")
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            opts[key] = argv[i + 1]
            i += 2
        else:
            opts[key] = True
            i += 1
    return opts


def build_scene(opts, look="day", doors=78):
    """Run build.py without its stills and return its globals. build.py reads its options from sys.argv."""
    sys.argv = ["build.py", "--", "--film", "--look", look, "--res", str(opts.get("res", "640x360")),
                "--samples", str(opts.get("samples", 12)), "--doors", str(doors)]
    g = {"__name__": "build", "__file__": os.path.join(HERE, "build.py")}
    exec(compile(open(g["__file__"], encoding="utf-8").read(), g["__file__"], "exec"), g)
    return g


def fit(g, keep_images=()):
    """Fit the machine, for animation only: the scanned plants are most of the polygons and a quarter of them
    reads the same at film size; 2k maps are wasted on a 960 px frame."""
    import bpy

    for mesh, _, _, _ in g["MODEL_CACHE"].values():
        if len(mesh.polygons) > 50000:
            carrier = bpy.data.objects.new("decimate_tmp", mesh)
            g["ROOT"].objects.link(carrier)
            carrier.modifiers.new("decimate", "DECIMATE").ratio = 0.25
            light = bpy.data.meshes.new_from_object(carrier.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(carrier, do_unlink=True)
            for o in bpy.data.objects:
                if o.data is mesh:
                    o.data = light
    for im in bpy.data.images:
        if im.name not in keep_images and not im.is_float and max(im.size) > 1024:
            im.scale(im.size[0] // 2, im.size[1] // 2)


def render_frames(scene, frames_dir, frames, minutes=1e9):
    """Render the frames not on disk yet; stop cleanly after `minutes` so the next run resumes."""
    import bpy

    os.makedirs(frames_dir, exist_ok=True)

    def path(frame):
        return os.path.join(frames_dir, f"f{frame:04d}.png")

    scene.render.use_persistent_data = True
    t_start, done = time.time(), 0
    for frame in frames:
        if os.path.exists(path(frame)) and os.path.getsize(path(frame)) > 0:
            continue
        if time.time() - t_start > float(minutes) * 60:
            break
        scene.frame_set(frame)
        scene.render.filepath = path(frame)
        bpy.ops.render.render(write_still=True)
        done += 1
    left = sum(1 for f in frames if not os.path.exists(path(f)))
    print(f"rendered {done} frames in {time.time() - t_start:.0f}s, {left} left")
    return left
