#!/usr/bin/env python3
"""Dump raw Unity component data for hard-to-read PlayMaker and MonoBehaviour objects.

Usage:
  .venv/bin/python tools/inspect_playmaker_components.py \
    --input extracted/data/data.unity3d \
    --gameobject Canvas \
    --gameobject PlayMakerGUI
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import UnityPy  # type: ignore


def safe_name(obj_data: Any) -> str:
    for attr in ("name", "m_Name"):
        value = getattr(obj_data, attr, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return "<unnamed>"


def clean_name(value: str) -> str:
    value = value.strip() or "unnamed"
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value)[:120]


def dump_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def summarize_typetree(tree: Any, depth: int = 0) -> Any:
    if depth > 2:
        return type(tree).__name__
    if isinstance(tree, dict):
        out: dict[str, Any] = {}
        for idx, (key, value) in enumerate(tree.items()):
            if idx >= 30:
                out["..."] = f"{len(tree) - 30} more keys"
                break
            out[str(key)] = summarize_typetree(value, depth + 1)
        return out
    if isinstance(tree, list):
        return [summarize_typetree(item, depth + 1) for item in tree[:10]]
    return tree


def collect_gameobjects(env: Any) -> dict[str, list[Any]]:
    targets: dict[str, list[Any]] = {}
    for obj in env.objects:
        if obj.type.name != "GameObject":
            continue
        try:
            data = obj.read()
        except Exception:
            continue
        name = safe_name(data)
        targets.setdefault(name, []).append(obj)
    return targets


def inspect_object_reader(object_reader: Any, output_dir: Path, path_id: int | None = None) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "path_id": path_id if path_id is not None else object_reader.path_id,
        "type": object_reader.type.name,
    }

    raw = object_reader.get_raw_data()
    raw_name = f"component_{summary['path_id']}_{object_reader.type.name}.bin"
    raw_path = output_dir / raw_name
    raw_path.write_bytes(raw)
    summary["raw_file"] = raw_name
    summary["raw_size"] = len(raw)

    try:
        data = object_reader.read()
        summary["readable"] = True
        summary["name"] = safe_name(data)
        if object_reader.type.name == "MonoBehaviour":
            try:
                script = data.m_Script.read()
                summary["script_name"] = safe_name(script)
            except Exception as exc:
                summary["script_error"] = str(exc)
    except Exception as exc:
        summary["readable"] = False
        summary["read_error"] = str(exc)

    try:
        typetree = object_reader.read_typetree(check_read=False)
        tree_name = f"component_{summary['path_id']}_{object_reader.type.name}.json"
        dump_json(output_dir / tree_name, summarize_typetree(typetree))
        summary["typetree_file"] = tree_name
    except Exception as exc:
        summary["typetree_error"] = str(exc)

    return summary


def inspect_component(component_ptr: Any, output_dir: Path) -> dict[str, Any]:
    object_reader = component_ptr.assetsfile.objects[component_ptr.path_id]
    return inspect_object_reader(object_reader, output_dir, component_ptr.path_id)


def inspect_gameobject(gameobject_obj: Any, output_dir: Path) -> dict[str, Any]:
    data = gameobject_obj.read()
    name = safe_name(data)
    go_dir = output_dir / f"gameobject_{clean_name(name)}_{gameobject_obj.path_id}"
    go_dir.mkdir(parents=True, exist_ok=True)

    result: dict[str, Any] = {
        "name": name,
        "path_id": gameobject_obj.path_id,
        "components": [],
    }

    for entry in getattr(data, "m_Component", []):
        try:
            result["components"].append(inspect_component(entry.component, go_dir))
        except Exception as exc:
            result["components"].append(
                {
                    "path_id": getattr(entry.component, "path_id", None),
                    "type": getattr(getattr(entry.component, "type", None), "name", "<unknown>"),
                    "inspect_error": str(exc),
                }
            )

    dump_json(go_dir / "summary.json", result)
    return result


def inspect_component_path_ids(env: Any, path_ids: list[int], output_dir: Path) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    obj_by_pid = {obj.path_id: obj for obj in env.objects}
    loose_dir = output_dir / "components"
    loose_dir.mkdir(parents=True, exist_ok=True)
    for path_id in path_ids:
        obj = obj_by_pid.get(path_id)
        if not obj:
            results.append({"path_id": path_id, "inspect_error": "object not found"})
            continue
        results.append(inspect_object_reader(obj, loose_dir, path_id))
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="extracted/data/data.unity3d")
    parser.add_argument("--out-dir", default="extracted/reports/playmaker_inspect")
    parser.add_argument("--gameobject", action="append", default=[])
    parser.add_argument("--component-pid", action="append", type=int, default=[])
    args = parser.parse_args()

    bundle_path = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    env = UnityPy.load(str(bundle_path))
    gameobjects = collect_gameobjects(env)

    target_names = args.gameobject or ["Canvas", "PlayMakerGUI", "TitleMenu", "MainMenuScreen"]
    summary: dict[str, Any] = {
        "input": str(bundle_path),
        "gameobjects": [],
        "components": [],
        "missing_gameobjects": [],
    }

    for name in target_names:
        matches = gameobjects.get(name, [])
        if not matches:
            summary["missing_gameobjects"].append(name)
            continue
        for match in matches:
            summary["gameobjects"].append(inspect_gameobject(match, out_dir))

    if args.component_pid:
        summary["components"] = inspect_component_path_ids(env, args.component_pid, out_dir)

    dump_json(out_dir / "inspect_summary.json", summary)
    print(f"Wrote: {out_dir / 'inspect_summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())