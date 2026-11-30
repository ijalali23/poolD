"""Download the CC0 Poly Haven assets the penthouse scene uses into $BLUEPRINT_ASSETS (default ./assets), skipping
what is already there. Textures as 2k jpg maps (diffuse, GL normal, roughness), models as 1k glTF, the sky as a 2k HDR.

Run: python fetch_assets.py
"""
import json
import os
import urllib.request

ROOT = os.environ.get("BLUEPRINT_ASSETS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets"))
UA = {"User-Agent": "asset-fetch"}
API = "https://api.polyhaven.com"
TEXTURES = ["herringbone_parquet", "marble_01", "wood_floor_deck", "oak_veneer_01", "rough_linen", "long_white_tiles",
            "concrete_floor_02",
            # the interior scheme (interior.py)
            "natural_walnut_veneer", "interior_tiles", "velour_velvet", "brown_leather", "cotton_jersey",
            "waffle_pique_cotton"]
MODELS = ["potted_plant_01", "potted_plant_02", "potted_plant_04", "modern_arm_chair_01", "outdoor_table_chair_set_01",
          "ceramic_vase_01", "ceramic_vase_02", "ceramic_vase_03", "ceramic_vase_04", "brass_vase_04", "brass_pot_01",
          "carved_wooden_elephant", "wicker_basket_01", "wooden_bowl_02", "planter_pot_clay",
          "mid_century_lounge_chair", "wooden_lantern_01", "stone_fire_pit"]
HDRIS = ["kloofendal_48d_partly_cloudy_puresky", "kloofendal_43d_clear_puresky"]


def fetch_json(path):
    return json.loads(urllib.request.urlopen(urllib.request.Request(f"{API}/{path}", headers=UA), timeout=60).read())


def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()
    with open(path, "wb") as f:
        f.write(data)


meta = {}
for name in TEXTURES:
    try:
        files = fetch_json(f"files/{name}")
    except Exception as e:  # an asset renamed upstream must not stop the rest
        print("texture", name, "unavailable:", e)
        continue
    maps = {}
    for key, short in [("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough")]:
        if key in files:
            maps[short] = os.path.join(ROOT, name, f"{short}.jpg")
            download(files[key]["2k"]["jpg"]["url"], maps[short])
    meta[name] = maps
    print("texture", name, sorted(maps))
for name in MODELS:
    try:
        gltf = fetch_json(f"files/{name}")["gltf"]["1k"]["gltf"]
    except Exception as e:
        print("model", name, "unavailable:", e)
        continue
    folder = os.path.join(ROOT, name)
    meta[name] = os.path.join(folder, os.path.basename(gltf["url"]))
    download(gltf["url"], meta[name])
    for rel, inc in gltf.get("include", {}).items():
        download(inc["url"], os.path.join(folder, rel))
    print("model", name)
for name in HDRIS:
    try:
        url = fetch_json(f"files/{name}")["hdri"]["2k"]["hdr"]["url"]
    except Exception as e:
        print("hdri", name, "unavailable:", e)
        continue
    meta[name] = os.path.join(ROOT, name, os.path.basename(url))
    download(url, meta[name])
    print("hdri", name)
with open(os.path.join(ROOT, "assets.json"), "w") as f:
    json.dump(meta, f, indent=1)
print("done", len(meta), "assets in", ROOT)
