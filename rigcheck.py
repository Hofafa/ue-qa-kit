"""Offline strict skeleton checks. Never print asset identifiers."""
import json
import math
import sys
from pathlib import Path


def check(assets, groups):
    def require(condition):
        if not condition:
            raise ValueError("Invalid input")

    require(isinstance(assets, dict) and isinstance(groups, list) and groups)
    errors = []
    for i, group in enumerate(groups):
        require(isinstance(group, dict) and set(group) == {"mesh", "clips"})
        clips = group["clips"]
        require(isinstance(clips, list) and clips)
        target = None
        for j, key in enumerate([group["mesh"]] + clips):
            require(isinstance(key, str) and key.strip())
            row = assets.get(key)
            where = f"group[{i}]." + (f"clips[{j-1}]" if j else "mesh")
            if row is None:
                errors.append(where + ": missing asset")
                continue
            require(isinstance(row, dict))
            if row.get("type") != ("AnimSequence" if j else "SkeletalMesh"):
                errors.append(where + ": unexpected asset type")
                continue
            rig = row.get("Skeleton")
            if not isinstance(rig, str) or rig.strip().lower() in ("", "none", "null"):
                errors.append(where + ": missing skeleton")
            elif not j:
                target = rig
            elif target and target != rig:
                errors.append(where + ": different skeleton reference")
            if j:
                try:
                    duration = float(str(row.get("SequenceLength")))
                except ValueError:
                    duration = 0
                if not math.isfinite(duration) or duration <= 0:
                    errors.append(where + ": invalid duration")
    return errors


def main(args):
    try:
        catalog, rules = args
        def read(path):
            return json.loads(Path(path).read_text(encoding="utf-8-sig"))
        errors = check(read(catalog)["assets"], read(rules))
    except (OSError, ValueError, KeyError, TypeError):
        print('{"error":"Expected a readable catalog and nonempty rules file"}')
        return 2
    print(json.dumps({"issues": errors}))
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
