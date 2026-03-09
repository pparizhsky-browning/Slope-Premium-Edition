#!/usr/bin/env python3
"""
Extract RectTransform, CanvasScaler, Button, and GameObject data from the main Unity
asset bundle and write a human-readable layout report.

Output: extracted/reports/ui_layout.txt

Usage:
    python3 tools/extract_ui_layout.py
"""

from __future__ import annotations

import os
import sys
from typing import Any, Dict, List, Optional, Tuple

import UnityPy  # type: ignore

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE = os.path.join(ROOT, "extracted", "data", "data.unity3d")
OUT = os.path.join(ROOT, "extracted", "reports", "ui_layout.txt")

# ---------------------------------------------------------------------------
# Target names we care most about
# ---------------------------------------------------------------------------
INTERESTING = {
    "canvas", "titlemenu", "mainmenuscreen", "clickarea", "button",
    "playbutton", "loginbutton", "leaderboardbutton", "creditsbutton",
    "hudleaderboard", "leaderboard", "soundbutton", "gameoverscreen",
    "scorescreen", "promoscreen", "backtobutton", "backtomenubutton",
    "gamescreen", "eventmanager", "eventystem",
}


def _interesting(name: str) -> bool:
    return name.lower().replace(" ", "").replace("_", "") in INTERESTING


# ---------------------------------------------------------------------------
# Safe helpers
# ---------------------------------------------------------------------------
def _read(obj) -> Optional[Any]:
    try:
        return obj.read()
    except Exception:
        return None


def _typetree(obj) -> Optional[Dict]:
    try:
        return obj.read_typetree()
    except Exception:
        return None


def _vec2(v) -> str:
    if v is None:
        return "None"
    try:
        return f"({v.x:.4f}, {v.y:.4f})"
    except Exception:
        try:
            return f"({v['x']:.4f}, {v['y']:.4f})"
        except Exception:
            return str(v)


def _pptr_name(pptr, go_names: Dict[int, str]) -> str:
    """Resolve a PPtr to a readable identifier."""
    if pptr is None:
        return "<null>"
    try:
        pid = pptr.path_id
        if pid in go_names:
            return f"{go_names[pid]} (pid={pid})"
        data = pptr.read()
        name = getattr(data, "m_Name", None) or getattr(data, "name", None)
        if name:
            return f"{name} (pid={pid})"
        return f"pid={pid}"
    except Exception:
        try:
            return f"pid={pptr.path_id}"
        except Exception:
            return "<unresolved>"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    lines: List[str] = []

    def out(*args) -> None:
        lines.append(" ".join(str(a) for a in args))

    def section(title: str) -> None:
        out()
        out("=" * 80)
        out(title)
        out("=" * 80)

    # ------------------------------------------------------------------
    # Load bundle
    # ------------------------------------------------------------------
    out(f"Bundle : {BUNDLE}")
    if not os.path.exists(BUNDLE):
        out("ERROR: bundle not found")
        _flush(lines)
        sys.exit(1)

    env = UnityPy.load(BUNDLE)
    all_objs = list(env.objects)
    out(f"Objects: {len(all_objs)}")

    # ------------------------------------------------------------------
    # Pass 1 – collect GameObject names  (path_id → name)
    # ------------------------------------------------------------------
    go_names: Dict[int, str] = {}
    for obj in all_objs:
        if obj.type.name != "GameObject":
            continue
        data = _read(obj)
        if data is None:
            continue
        name = getattr(data, "m_Name", None) or getattr(data, "name", "") or ""
        go_names[obj.path_id] = name

    out(f"GameObjects found: {len(go_names)}")

    # ------------------------------------------------------------------
    # Section: GameObjects
    # ------------------------------------------------------------------
    section("GAMEOBJECTS")
    for pid in sorted(go_names):
        name = go_names[pid]
        tag = "  <<<" if _interesting(name) else ""
        out(f"  pid={pid:<6}  {name}{tag}")

    # ------------------------------------------------------------------
    # Pass 2 – RectTransforms with parent/children chain
    # ------------------------------------------------------------------
    section("RECTTRANSFORMS")

    rt_data_map: Dict[int, Tuple[str, Any, Any]] = {}  # pid → (go_name, data, typetree)

    for obj in all_objs:
        if obj.type.name != "RectTransform":
            continue

        data = _read(obj)
        tree = _typetree(obj)

        # Resolve owning GameObject
        go_name = "<unknown>"
        try:
            go_ref = getattr(data, "m_GameObject", None) if data else None
            if go_ref is not None:
                go_pid = go_ref.path_id
                go_name = go_names.get(go_pid, f"pid={go_pid}")
        except Exception:
            pass

        rt_data_map[obj.path_id] = (go_name, data, tree)

    # Helper to pull a field from data or typetree
    def _field(data, tree, name: str):
        if data is not None:
            val = getattr(data, name, None)
            if val is not None:
                return val
        if tree is not None:
            return tree.get(name)
        return None

    for pid, (go_name, data, tree) in sorted(rt_data_map.items()):
        tag = "  <<<" if _interesting(go_name) else ""
        out()
        out(f"  RectTransform  pid={pid}  GameObject={go_name}{tag}")

        anchored = _field(data, tree, "m_AnchoredPosition")
        anchor_min = _field(data, tree, "m_AnchorMin")
        anchor_max = _field(data, tree, "m_AnchorMax")
        size_delta = _field(data, tree, "m_SizeDelta")
        pivot = _field(data, tree, "m_Pivot")

        out(f"    m_AnchoredPosition : {_vec2(anchored)}")
        out(f"    m_AnchorMin        : {_vec2(anchor_min)}")
        out(f"    m_AnchorMax        : {_vec2(anchor_max)}")
        out(f"    m_SizeDelta        : {_vec2(size_delta)}")
        out(f"    m_Pivot            : {_vec2(pivot)}")

        # Parent
        try:
            parent_ref = _field(data, tree, "m_Father")
            if parent_ref is not None:
                out(f"    m_Father           : {_pptr_name(parent_ref, go_names)}")
        except Exception:
            pass

        # Children count
        try:
            children = _field(data, tree, "m_Children")
            if children:
                child_count = len(children)
                out(f"    m_Children         : {child_count} child(ren)")
                for child_ref in children:
                    try:
                        out(f"      - {_pptr_name(child_ref, go_names)}")
                    except Exception:
                        out(f"      - <unresolved>")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Section: CanvasScaler
    # ------------------------------------------------------------------
    section("CANVAS SCALER")

    found_cs = False

    # Strategy A: MonoBehaviour with script named "CanvasScaler"
    for obj in all_objs:
        if obj.type.name != "MonoBehaviour":
            continue
        data = _read(obj)
        if data is None:
            continue

        script_name = ""
        try:
            script_ref = getattr(data, "m_Script", None)
            if script_ref is not None:
                sd = script_ref.read()
                script_name = getattr(sd, "m_Name", "") or getattr(sd, "name", "") or ""
        except Exception:
            pass

        if "canvasscaler" not in script_name.lower():
            continue

        found_cs = True
        go_name = "<unknown>"
        try:
            go_ref = getattr(data, "m_GameObject", None)
            if go_ref is not None:
                go_name = go_names.get(go_ref.path_id, f"pid={go_ref.path_id}")
        except Exception:
            pass

        out(f"  [MonoBehaviour CanvasScaler]  pid={obj.path_id}  GameObject={go_name}")

        tree = _typetree(obj)
        attrs = [
            "m_UiScaleMode", "m_ReferenceResolution", "m_ScreenMatchMode",
            "m_MatchWidthOrHeight", "m_ReferencePixelsPerUnit",
            "m_ScaleFactor", "m_PhysicalUnit", "m_FallbackScreenDPI",
            "m_DefaultSpriteDPI",
        ]
        for attr in attrs:
            val = getattr(data, attr, None)
            if val is None and tree:
                val = tree.get(attr)
            if val is not None:
                out(f"    {attr} = {val}")

    # Strategy B: standalone CanvasScaler type (Unity 5.x serialises as MonoBehaviour,
    # but check just in case)
    for obj in all_objs:
        if obj.type.name != "CanvasScaler":
            continue
        found_cs = True
        data = _read(obj)
        out(f"  [CanvasScaler type]  pid={obj.path_id}")
        if data:
            for attr in dir(data):
                if attr.startswith("m_"):
                    out(f"    {attr} = {getattr(data, attr, None)}")

    if not found_cs:
        out("  (No CanvasScaler found — may be embedded in binary data)")

    # ------------------------------------------------------------------
    # Section: All Canvas objects
    # ------------------------------------------------------------------
    section("CANVAS COMPONENTS")
    for obj in all_objs:
        if obj.type.name != "Canvas":
            continue
        data = _read(obj)
        tree = _typetree(obj)
        go_name = "<unknown>"
        try:
            go_ref = _field(data, tree, "m_GameObject")
            if go_ref is not None:
                go_name = go_names.get(go_ref.path_id, f"pid={go_ref.path_id}")
        except Exception:
            pass
        render_mode = _field(data, tree, "m_RenderMode")
        sort_order = _field(data, tree, "m_SortingOrder")
        out(f"  pid={obj.path_id}  GameObject={go_name}  RenderMode={render_mode}  SortingOrder={sort_order}")

    # ------------------------------------------------------------------
    # Section: Unity UI Buttons
    # ------------------------------------------------------------------
    section("UNITY UI BUTTONS")
    for obj in all_objs:
        if obj.type.name != "MonoBehaviour":
            continue
        data = _read(obj)
        if data is None:
            continue

        script_name = ""
        try:
            script_ref = getattr(data, "m_Script", None)
            if script_ref is not None:
                sd = script_ref.read()
                script_name = getattr(sd, "m_Name", "") or getattr(sd, "name", "") or ""
        except Exception:
            pass

        if script_name.lower() != "button":
            continue

        go_name = "<unknown>"
        try:
            go_ref = getattr(data, "m_GameObject", None)
            if go_ref is not None:
                go_name = go_names.get(go_ref.path_id, f"pid={go_ref.path_id}")
        except Exception:
            pass

        tag = "  <<<" if _interesting(go_name) else ""
        out(f"  [Button]  pid={obj.path_id}  GameObject={go_name}{tag}")

        # Try to read onClick persistent calls
        tree = _typetree(obj)
        if tree:
            on_click = tree.get("m_OnClick")
            if on_click:
                calls = on_click.get("m_PersistentCalls", {}).get("m_Calls", [])
                if calls:
                    for call in calls:
                        target = call.get("m_Target", {})
                        method = call.get("m_MethodName", "<?>")
                        args = call.get("m_Arguments", {})
                        out(f"    onClick → {method}  target={target}  args={args}")
                else:
                    out("    onClick: (no persistent calls)")
            else:
                out("    onClick: (not in typetree)")
        else:
            out("    onClick: (typetree unavailable)")

    # ------------------------------------------------------------------
    # Section: PlayMakerFSM MonoBehaviours
    # ------------------------------------------------------------------
    section("PLAYMAKER FSM COMPONENTS")
    for obj in all_objs:
        if obj.type.name != "MonoBehaviour":
            continue
        data = _read(obj)
        if data is None:
            continue

        script_name = ""
        try:
            script_ref = getattr(data, "m_Script", None)
            if script_ref is not None:
                sd = script_ref.read()
                script_name = getattr(sd, "m_Name", "") or getattr(sd, "name", "") or ""
        except Exception:
            pass

        if "playmakerfsm" not in script_name.lower():
            continue

        go_name = "<unknown>"
        try:
            go_ref = getattr(data, "m_GameObject", None)
            if go_ref is not None:
                go_name = go_names.get(go_ref.path_id, f"pid={go_ref.path_id}")
        except Exception:
            pass

        tag = "  <<<" if _interesting(go_name) else ""
        out(f"  [PlayMakerFSM]  pid={obj.path_id}  GameObject={go_name}{tag}")

        # Try typetree for FSM name and event list
        tree = _typetree(obj)
        if tree:
            fsm = tree.get("fsm") or tree.get("_fsm") or tree.get("m_Fsm")
            if isinstance(fsm, dict):
                fsm_name = fsm.get("name") or fsm.get("m_Name", "")
                out(f"    FSM name: {fsm_name}")
                events = fsm.get("events", [])
                if events:
                    out(f"    events ({len(events)}):")
                    for ev in events:
                        ev_name = ev.get("name") if isinstance(ev, dict) else str(ev)
                        out(f"      - {ev_name}")
                states = fsm.get("states", [])
                if states:
                    out(f"    states ({len(states)}):")
                    for st in states:
                        st_name = st.get("name") if isinstance(st, dict) else str(st)
                        transitions = []
                        if isinstance(st, dict):
                            for tr in st.get("transitions", []):
                                ev = tr.get("fsmEvent", {})
                                ev_name = ev.get("name", "?") if isinstance(ev, dict) else str(ev)
                                to_state = tr.get("toState", "?")
                                transitions.append(f"{ev_name}→{to_state}")
                        tr_str = "  [" + ", ".join(transitions) + "]" if transitions else ""
                        out(f"      - {st_name}{tr_str}")

    # ------------------------------------------------------------------
    # Section: EventTrigger / PlayMakerMouseEvents on clickArea
    # ------------------------------------------------------------------
    section("PLAYMAKER MOUSE EVENTS COMPONENTS")
    for obj in all_objs:
        if obj.type.name != "MonoBehaviour":
            continue
        data = _read(obj)
        if data is None:
            continue

        script_name = ""
        try:
            script_ref = getattr(data, "m_Script", None)
            if script_ref is not None:
                sd = script_ref.read()
                script_name = getattr(sd, "m_Name", "") or getattr(sd, "name", "") or ""
        except Exception:
            pass

        if "mouseevent" not in script_name.lower() and "clickprevent" not in script_name.lower():
            continue

        go_name = "<unknown>"
        try:
            go_ref = getattr(data, "m_GameObject", None)
            if go_ref is not None:
                go_name = go_names.get(go_ref.path_id, f"pid={go_ref.path_id}")
        except Exception:
            pass

        out(f"  [{script_name}]  pid={obj.path_id}  GameObject={go_name}")
        tree = _typetree(obj)
        if tree:
            for k, v in tree.items():
                if not k.startswith("m_Script"):
                    out(f"    {k} = {v}")

    # ------------------------------------------------------------------
    # Section: All MonoBehaviour scripts summary
    # ------------------------------------------------------------------
    section("ALL MONOBEHAVIOUR SCRIPTS (summary)")
    script_map: Dict[str, List[Tuple[int, str]]] = {}
    for obj in all_objs:
        if obj.type.name != "MonoBehaviour":
            continue
        data = _read(obj)
        if data is None:
            continue
        script_name = "<no script>"
        try:
            script_ref = getattr(data, "m_Script", None)
            if script_ref is not None:
                sd = script_ref.read()
                script_name = getattr(sd, "m_Name", "") or getattr(sd, "name", "") or "<no name>"
        except Exception:
            script_name = "<error>"
        go_name = "<unknown>"
        try:
            go_ref = getattr(data, "m_GameObject", None)
            if go_ref is not None:
                go_name = go_names.get(go_ref.path_id, f"pid={go_ref.path_id}")
        except Exception:
            pass
        script_map.setdefault(script_name, []).append((obj.path_id, go_name))

    for script_name in sorted(script_map):
        entries = script_map[script_name]
        out(f"  {script_name}  ({len(entries)} instance(s))")
        for pid, go_name in entries:
            out(f"    pid={pid}  GameObject={go_name}")

    # ------------------------------------------------------------------
    # Section: Object type counts
    # ------------------------------------------------------------------
    section("OBJECT TYPE COUNTS")
    counts: Dict[str, int] = {}
    for obj in all_objs:
        counts[obj.type.name] = counts.get(obj.type.name, 0) + 1
    for k in sorted(counts, key=lambda x: -counts[x]):
        out(f"  {k:<35} {counts[k]}")

    # ------------------------------------------------------------------
    # Flush output
    # ------------------------------------------------------------------
    _flush(lines)
    print(f"\nDone — output written to:\n  {OUT}")


def _flush(lines: List[str]) -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    # Also print to stdout so the caller can see it
    print("\n".join(lines))


if __name__ == "__main__":
    main()
