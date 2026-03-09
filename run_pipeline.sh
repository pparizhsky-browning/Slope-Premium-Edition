#!/usr/bin/env bash
# ============================================================================
# Slope™: Premium Edition — Full Build Pipeline
# Run this once from the repo root to apply all branding and rebuild the game.
#
#   cd /workspaces/Slope-Premium-Edition
#   chmod +x run_pipeline.sh && ./run_pipeline.sh
# ============================================================================
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
cd "$REPO"

echo ""
echo "╔════════════════════════════════════════════════════════╗"
echo "║      SLOPE™: PREMIUM EDITION — Build Pipeline         ║"
echo "╚════════════════════════════════════════════════════════╝"
echo ""

ENABLE_TEXTURE_OVERRIDES="${ENABLE_TEXTURE_OVERRIDES:-0}"

# ── Step 0: Install Python dependencies ─────────────────────────────────────
echo "→ Installing Python deps (Pillow, UnityPy, brotli)…"
pip install --quiet Pillow unitypy brotli

# ── Step 1: Optionally generate texture overrides ───────────────────────────
if [ "$ENABLE_TEXTURE_OVERRIDES" = "1" ]; then
  echo "→ Generating branded UI texture overrides…"
  python tools/generate_neon_overrides.py
  echo "   ✓ Texture overrides regenerated"
else
  echo "→ Keeping original Unity textures (ENABLE_TEXTURE_OVERRIDES=0)"
fi

# ── Step 2: Protect originals with one-time backups ─────────────────────────
DATA_ORIG="extracted/data/data.unity3d"
DATA_BAK="extracted/data/data.unity3d.bak"
META="extracted/data/Il2CppData/Metadata/global-metadata.dat"
META_BAK="extracted/data/Il2CppData/Metadata/global-metadata.dat.bak"

if [ ! -f "$DATA_BAK" ]; then
  echo "→ Backing up original data.unity3d…"
  cp "$DATA_ORIG" "$DATA_BAK"
fi
if [ ! -f "$META_BAK" ]; then
  echo "→ Backing up original global-metadata.dat…"
  cp "$META" "$META_BAK"
fi
echo "   ✓ Originals protected (.bak files)"

# Always restore from clean backups so re-runs are idempotent
cp "$DATA_BAK" "$DATA_ORIG"
cp "$META_BAK" "$META"

# ── Step 3: Optionally apply texture overrides to Unity data bundle ─────────
if [ "$ENABLE_TEXTURE_OVERRIDES" = "1" ]; then
  echo "→ Applying texture overrides to Unity bundle…"
  python tools/apply_texture_overrides.py --config branding/texture_overrides.json
  echo "   ✓ Modified bundle: extracted/data/data.modified.unity3d"
else
  cp "$DATA_BAK" extracted/data/data.modified.unity3d
  echo "   ✓ Original textures preserved"
fi

# ── Step 4: Apply quick-rebrand text patches to IL2CPP metadata ─────────────
echo "→ Patching UI text strings in global-metadata.dat…"
python tools/apply_ui_text_replacements.py \
    --metadata "$META" \
    --config   branding/ui_text_quick_rebrand.json \
    --output   "$META"
echo "   ✓ Text patches applied"

# ── Step 5: Replace Unity UI fonts with Rajdhani ────────────────────────────
echo "→ Replacing Unity UI fonts with Rajdhani…"
python tools/replace_fonts.py
echo "   ✓ Unity fonts updated"

# ── Step 6: Promote selected bundle as active bundle for rebuild ────────────
echo "→ Preparing Unity bundle for archive rebuild…"
cp extracted/data/data.modified.unity3d "$DATA_ORIG"
echo "   ✓ data.unity3d updated"

# ── Step 7: Rebuild UnityWebData archive ────────────────────────────────────
echo "→ Rebuilding Build/slope_data.unityweb…"
python tools/rebuild_unitywebdata.py \
    --original    extracted/raw/slope_data.bin \
    --overlay-dir extracted/data \
    --output      Build/slope_data.unityweb
echo "   ✓ Build/slope_data.unityweb rebuilt"

# ── Step 8: Sync branding from name.md ──────────────────────────────────────
echo "→ Syncing brand name from name.md…"
python tools/sync_branding_from_name.py
echo "   ✓ Brand name synced"

echo ""
echo "╔════════════════════════════════════════════════════════╗"
echo "║            ✅  Build complete!                         ║"
echo "║   Test with:  python serve.py                         ║"
echo "╚════════════════════════════════════════════════════════╝"
echo ""
