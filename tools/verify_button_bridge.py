#!/usr/bin/env python3

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = ROOT / "index.html"


def require(condition: bool, message: str, failures: list[str]) -> None:
    if not condition:
        failures.append(message)


def extract_button_coord(source: str, name: str) -> tuple[float, float] | None:
    pattern = rf"{re.escape(name)}\s*:\s*\{{\s*x:\s*([0-9.]+),\s*y:\s*([0-9.]+)"
    match = re.search(pattern, source)
    if not match:
        return None
    return float(match.group(1)), float(match.group(2))


def main() -> int:
    text = INDEX_HTML.read_text(encoding="utf-8")
    failures: list[str] = []

    for button_id in [
        'btn-login',
        'btn-leaderboard',
        'btn-credits',
        'btn-settings',
        'btn-download',
    ]:
        require(f'id="{button_id}"' in text, f"missing menu button markup for {button_id}", failures)

    require("document.querySelector('.btn-primary').addEventListener('click'" in text,
            "PLAY button listener is missing", failures)
    require("document.getElementById('btn-login').addEventListener('click'" in text,
            "LOGIN button listener is missing", failures)
    require("document.getElementById('btn-leaderboard').addEventListener('click'" in text,
            "LEADERBOARD button listener is missing", failures)
    require("document.getElementById('btn-credits').addEventListener('click'" in text,
            "CREDITS button listener is missing", failures)
    require("openCreditsMenu()" in text,
            "credits menu helper is missing", failures)
    require("Made by Peter Parizhsky" in text,
            "premium edition credit is missing from credits menu", failures)
    require("game by @RobKaySF" in text,
            "original game credit is missing from credits menu", failures)
    require("music by @SynthR" in text,
            "music credit is missing from credits menu", failures)
    require("published by @Y8.com" in text,
            "publisher credit is missing from credits menu", failures)

    require("dispatchTouchTap" in text, "touch fallback dispatcher is missing", failures)
    require("safeDispatch(canvas, PointerEvent, 'pointerdown'" in text,
            "pointerdown dispatch is missing", failures)
    require("safeDispatch(canvas, MouseEvent, 'mousedown'" in text,
            "mousedown dispatch is missing", failures)

    require("REPORT_DERIVED_BUTTONS" in text, "report-derived anchor map is missing", failures)
    require("BUTTON_FALLBACK_PATTERNS" in text, "button fallback sweep map is missing", failures)
    require("addCandidates(REPORT_DERIVED_BUTTONS[buttonKey], '#report')" in text,
            "report-derived fallback candidates are not applied", failures)

    require("method: 'LoginRegister'" in text,
            "login direct message route is missing", failures)
    require("target: 'IDNET(Idnet.cs)'" in text,
            "login target object is missing", failures)

    credits_coord = extract_button_coord(text, "credits")
    require(credits_coord is not None, "credits default coordinate is missing", failures)
    if credits_coord is not None:
        require(0.45 <= credits_coord[0] <= 0.55 and 0.62 <= credits_coord[1] <= 0.66,
                f"credits default coordinate drifted to {credits_coord}", failures)

    require("method: 'RefreshShowLeaderboard'" in text,
            "leaderboard direct message route is missing", failures)
    require("mode: 'message+click-fallback'" in text,
            "leaderboard guarded fallback mode is missing", failures)
    require("buttonKey: 'leaderboard'" in text,
            "leaderboard fallback button anchor is missing", failures)

    if failures:
        print("button-bridge verification failed:")
        for failure in failures:
            print(f" - {failure}")
        return 1

        print("button-bridge verification passed")
        print(" - menu button markup present")
        print(" - play/login/leaderboard/credits listeners present")
        print(" - synthetic dispatch covers pointer, mouse, and touch")
        print(" - login and leaderboard use direct ID.net message routes")
        print(" - credits open a dedicated Premium Edition menu")
        print(" - report-derived fallback anchors are enabled")
        print(f" - credits default coordinate: {credits_coord}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())