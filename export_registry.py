"""Run inside Unreal Editor with Python scripting enabled."""
import json
from pathlib import Path
import unreal

registry = unreal.AssetRegistryHelpers.get_asset_registry()
if hasattr(registry, "scan_paths_synchronous"):
    registry.scan_paths_synchronous(["/Game"], True)
else:
    registry.search_all_assets(True)
    registry.wait_for_completion()
rows = {}
for item in registry.get_assets_by_path("/Game", recursive=True):
    kind = str(item.asset_class_path.asset_name)
    if kind not in ("SkeletalMesh", "AnimSequence", "StaticMesh"):
        continue
    row = {"type": kind}
    tags = {"StaticMesh": ("Triangles", "LODs", "Materials", "CollisionPrims"),
            "SkeletalMesh": ("Skeleton",), "AnimSequence": ("Skeleton", "SequenceLength")}
    for tag in tags[kind]:
        value = item.get_tag_value(tag)
        if value is not None:
            row[tag] = str(value)
    rows[str(item.package_name)] = row

folder = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()))
with (folder / "registry.private.json").open("x", encoding="utf-8") as output:
    json.dump({"assets": rows}, output)
