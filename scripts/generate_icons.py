#!/usr/bin/env python3
"""Package Eva's Platinum Eclipse portrait for each application.

The original assets/eva-logo.png is never modified. Run
node scripts/generate-icons.mjs to refresh the committed products and
node scripts/generate-icons.mjs --check to verify them. Release builders
can supply --source and --out to keep flavored desktop icons separate.

The platform SVGs supply the outline, including the inset macOS Dock grid.
Only canary and commit builds add a colored rim. Icon Composer masks its
own full-bleed artwork. Both terminal clients ship the same cell data so
neither needs an image decoder or graphics protocol at startup.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from defusedxml import ElementTree as SafeET
from PIL import IcnsImagePlugin, IcoImagePlugin, Image, ImageOps

try:
    import resvg_py
except ImportError:
    sys.exit(
        "resvg-py is missing: run the generator with a Hermes runtime interpreter\n"
        "  (HERMES_PYTHON=<hermes venv python> node scripts/generate-icons.mjs)"
    )

# Copy of hermes_cli.update_channel._CANARY_TAG_RE: builders run this renderer
# on the runtime dependencies without the application package installed
# (Docker, bundles). See tests/scripts/test_commit_claim_icons.py.
_CANARY_TAG_RE = re.compile(
    r"^canary\.(?P<stamp>20\d{6}T\d{6}Z)-v(?P<core>(?:0|[1-9]\d{0,2})\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*))$"
)
# Commit claims use the same stamped grammar, but retain the SHA badge identity.
_COMMIT_TAG_RE = re.compile(_CANARY_TAG_RE.pattern.replace("canary", "commit"))

DARK_HEX = "#0d1117"
ICON_CANVAS = 1024

# ─── MSIX (Windows) asset catalog ───────────────────────────────────────────
# The manifest names only the base files; Windows resolves each through
# resource qualifiers. targetsize-* is what the taskbar, Start and search
# draw — an exact bitmap per slot, so nothing is ever upscaled (the bare 44px
# tile was) — and altform-unplated / altform-lightunplated are the dark- and
# light-theme forms Windows requires to exist even when identical (without
# them it plates the icon itself). electron-builder runs makepri + `makeappx
# /l` as soon as one qualified asset is staged (app-builder-lib
# winAppUtil.isScaledAssetsProvided), so the qualifiers alone wire this in.
APPX_DIR = "apps/desktop/assets/appx"
APPX_SCALES = (100, 125, 150, 200, 400)
APPX_TARGET_SIZES = (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256)
# Base size at scale-100; the wide tile keeps its 100px squircle centered.
APPX_LOGOS: dict[str, int | tuple[int, int]] = {
    "Square44x44Logo": 44,
    "Square150x150Logo": 150,
    "StoreLogo": 50,
    "Wide310x150Logo": (310, 150),
}
# Theme-qualified taskbar forms: (qualifier suffix, render kind). Dark theme
# gets the dark tile like macOS dark mode does; the unqualified file stays the
# light tile for hosts that ignore qualifiers.
APPX_ALTFORMS = (("", "png"), ("_altform-unplated", "png_dark"), ("_altform-lightunplated", "png"))


def appx_scaled(base: int, scale: int) -> int:
    # Microsoft's tables round up (150 @ 125% = 188, 50 @ 125% = 63).
    return math.ceil(base * scale / 100 - 1e-9)


def appx_targets() -> list[tuple[str, str, object]]:
    targets: list[tuple[str, str, object]] = []
    for name, base in APPX_LOGOS.items():
        for scale in APPX_SCALES:
            qualifier = "" if scale == 100 else f".scale-{scale}"
            if isinstance(base, tuple):
                w, h = base
                arg: object = (appx_scaled(w, scale), appx_scaled(h, scale), appx_scaled(100, scale))
                targets.append((f"{APPX_DIR}/{name}{qualifier}.png", "wide", arg))
            else:
                targets.append((f"{APPX_DIR}/{name}{qualifier}.png", "png", appx_scaled(base, scale)))
    for size in APPX_TARGET_SIZES:
        for suffix, kind in APPX_ALTFORMS:
            targets.append((f"{APPX_DIR}/Square44x44Logo.targetsize-{size}{suffix}.png", kind, size))
    return targets


APPX_TARGETS = appx_targets()


# (relpath, kind, arg)
TARGETS: list[tuple[str, str, object]] = [
    ("assets/icon-master.svg", "svg", None),
    ("assets/icon-master-dark.svg", "svg_dark", None),
    ("apps/desktop/assets/icon.png", "png", 1024),
    ("apps/desktop/assets/icon.ico", "ico", [16, 24, 32, 48, 64, 128, 256]),
    ("apps/desktop/assets/icon.icns", "icns", None),
    ("apps/desktop/assets/icon-dark.png", "png_dark", 1024),
    ("apps/desktop/assets/icon-dark.ico", "ico_dark", [16, 24, 32, 48, 64, 128, 256]),
    ("apps/desktop/assets/icon-dark.icns", "icns_dark", None),
    ("apps/desktop/packaging/dmg-volume.icns", "icns", None),
    ("apps/desktop/assets/icon.icon/icon.json", "icon_manifest", None),
    ("apps/desktop/assets/icon.icon/Assets/art-light.png", "icon_art", "light"),
    ("apps/desktop/assets/icon.icon/Assets/art-dark.png", "icon_art", "dark"),
    ("apps/desktop/assets/icon.icon/Assets/mono.png", "icon_mono", None),
    *APPX_TARGETS,
    ("apps/desktop/public/apple-touch-icon.png", "png", 180),
    ("apps/desktop/public/favicon.ico", "ico", [16, 32, 48]),
    ("apps/desktop/src/assets/eva-boot.png", "png", 128),
    # The dev-run Dock icon (app.dock.setIcon): same mac grid as the icns.
    ("apps/desktop/assets/icon-mac.png", "png_mac", 1024),
    ("apps/desktop/public/eva.png", "png", 256),
    ("apps/desktop/public/hermes.png", "png", 256),
    ("apps/bootstrap-installer/src-tauri/icons/32x32.png", "png", 32),
    ("apps/bootstrap-installer/src-tauri/icons/128x128.png", "png", 128),
    ("apps/bootstrap-installer/src-tauri/icons/128x128@2x.png", "png", 256),
    ("apps/bootstrap-installer/src-tauri/icons/icon.ico", "ico", [16, 32, 64, 128, 256]),
    ("apps/bootstrap-installer/src-tauri/icons/icon.icns", "icns", None),
    # Tauri's bundler compiles an Icon Composer package from `bundle.icon`
    # (actool >= 26) into Assets.car; the unbranded twin of the desktop package.
    ("apps/bootstrap-installer/src-tauri/icons/icon.icon/icon.json", "icon_manifest", None),
    ("apps/bootstrap-installer/src-tauri/icons/icon.icon/Assets/art-light.png", "icon_art", "light"),
    ("apps/bootstrap-installer/src-tauri/icons/icon.icon/Assets/art-dark.png", "icon_art", "dark"),
    ("apps/bootstrap-installer/src-tauri/icons/icon.icon/Assets/mono.png", "icon_mono", None),
    ("apps/bootstrap-installer/public/eva.png", "png", 256),
    ("hermes_cli/assets/eva.png", "png", 168),
    ("hermes_cli/data/eva.json", "terminal", None),
    ("ui-tui/src/eva.json", "terminal", None),
    ("apps/docs/public/img/logo.png", "png", 256),
    ("apps/docs/public/img/logo-dark.png", "png_dark", 256),
    ("apps/docs/public/img/favicon-16x16.png", "png", 16),
    ("apps/docs/public/img/favicon-32x32.png", "png", 32),
    ("apps/docs/public/img/apple-touch-icon.png", "png", 180),
    ("apps/docs/public/img/favicon.ico", "ico", [16, 32, 48]),
    ("apps/docs/public/img/favicon.svg", "svg_copy", None),
    ("web/public/apple-touch-icon.png", "png", 180),
    ("web/public/favicon.ico", "ico", [16, 32, 48]),
]

class IconArt:
    """Read once and share the same pixels across matching packaging targets."""

    def __init__(self, source: Path, *, colors: tuple[str, str] | None = None, commit: str = ""):
        self.colors = colors
        self.commit = commit
        self.backgrounds = source / "assets/backgrounds"
        with Image.open(source / "assets/eva-logo.png") as portrait:
            if portrait.width != portrait.height:
                raise ValueError("Eva's portrait must be square")
            self.portrait = portrait.convert("RGB")
        self.tiles: dict[tuple[int, str], Image.Image] = {}


def background_inner(art: IconArt, name: str) -> tuple[str, int, int]:
    """Inner content + (width, height) of a background SVG asset."""
    text = (art.backgrounds / name).read_text(encoding="utf-8-sig")
    if art.colors:
        text = text.replace('fill="#ffffff"', f'fill="{art.colors[0]}"')
        text = text.replace(f'fill="{DARK_HEX}"', f'fill="{art.colors[1]}"')
    root = SafeET.fromstring(text)
    m = re.fullmatch(r"0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)", root.get("viewBox", ""))
    assert m, f"cannot parse viewBox of {name}"
    w, h = float(m.group(1)), float(m.group(2))
    # Editor exports include XML declarations and root-scoped namespaces.
    # Parse away the prolog and retain child namespaces when embedding.
    inner = "".join(ET.tostring(child, encoding="unicode") for child in root)
    return inner, int(w), int(h)


# Five-by-seven lowercase hexadecimal glyphs, one five-bit row at a time.
# Vector cells keep release builds deterministic without any installed fonts.
HEX_GLYPHS = {
    "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 2, 4, 8, 31),
    "3": (30, 1, 1, 14, 1, 1, 30),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "5": (31, 16, 16, 30, 1, 1, 30),
    "6": (14, 16, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 1, 14),
    "a": (0, 0, 14, 1, 15, 17, 15),
    "b": (16, 16, 30, 17, 17, 17, 30),
    "c": (0, 0, 14, 16, 16, 17, 14),
    "d": (1, 1, 15, 17, 17, 17, 15),
    "e": (0, 0, 14, 17, 31, 16, 14),
    "f": (6, 9, 8, 28, 8, 8, 8),
}


# Commit badge plate and glyph origin on the 1024 canvas.
BADGE_RECT = (160, 28, 704, 152)
BADGE_GLYPH_ORIGIN = (184, 48)
# Below this edge length a direct render carries no badge: the plate's top
# row is then under one device pixel from the badge, whose anti-aliased edge
# would stack coverage on the tile's own corner pixels and change the alpha
# channel between flavors. Nobody reads a SHA at 16px anyway.
BADGE_MIN_SIZE = 32


def commit_layer(commit: str, bg: str) -> str:
    cells = []
    gx, gy = BADGE_GLYPH_ORIGIN
    for index, char in enumerate(commit[:7]):
        for row, bits in enumerate(HEX_GLYPHS[char]):
            for col in range(5):
                if bits & (1 << (4 - col)):
                    x, y = gx + (index * 6 + col) * 16, gy + row * 16
                    cells.append(f"M{x} {y}h16v16h-16z")
    # The badge follows the tile's mac HIG inset, never the outer canvas.
    transform = f' transform="translate(100 100) scale({824 / 1024})"' if "-mac-" in bg else ""
    bx, by, bw, bh = BADGE_RECT
    return (
        f'<g{transform}><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="24" fill="#000000"/>'
        f'<path fill="#ffffff" d="{"".join(cells)}"/></g>'
    )


def render_layer(contents: str, size: int) -> Image.Image:
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">{contents}</svg>'
    data = resvg_py.svg_to_bytes(svg_string=svg, width=size, height=size)
    return Image.open(io.BytesIO(data)).convert("RGBA")


def tile_image(art: IconArt, size: int, appearance: str = "light") -> Image.Image:
    """Fit the whole portrait to the platform grid. Mask after applying any release badge."""
    key = (size, appearance if art.colors else appearance.replace("dark", "light"))
    if key not in art.tiles:
        art.tiles[key] = _draw_tile(art, size, appearance)
    return art.tiles[key]


def _draw_tile(art: IconArt, size: int, appearance: str) -> Image.Image:
    name = f"squircle-{appearance}.svg"
    if appearance.startswith("layer-"):
        # Icon Composer applies the system mask to a full-bleed layer.
        extent = size
        plate = Image.new("RGBA", (size, size), (art.colors or ("#ffffff", DARK_HEX))[appearance == "layer-dark"])
    else:
        inner, width, height = background_inner(art, name)
        tile = SafeET.fromstring(f"<g>{inner}</g>").find("{http://www.w3.org/2000/svg}rect")
        if tile is None or width != height or width != ICON_CANVAS:
            raise ValueError(f"Invalid icon template {name}")
        extent = round(size * float(tile.attrib["width"]) / width)
        plate = render_layer(inner, size)
    alpha = plate.getchannel("A")
    if art.colors:
        extent -= 2 * max(1, round(extent * 0.045))
    portrait = art.portrait.resize((extent, extent), Image.Resampling.LANCZOS)
    offset = (size - extent) // 2
    plate.paste(portrait, (offset, offset))
    if art.commit and size >= BADGE_MIN_SIZE:
        plate.alpha_composite(render_layer(commit_layer(art.commit, name), size))
    plate.putalpha(alpha)
    return plate


def svg_icon(art: IconArt) -> bytes:
    """Keep standalone SVG consumers working without an external resource lookup."""
    buf = io.BytesIO()
    tile_image(art, 256).save(buf, "PNG", compress_level=0)
    png = base64.b64encode(buf.getvalue()).decode("ascii")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">\n'
        '  <title>Eva</title>\n'
        f'  <image width="256" height="256" href="data:image/png;base64,{png}"/>\n'
        '</svg>\n'
    ).encode()


def terminal_art(art: IconArt) -> bytes:
    """A pair of square pixels per terminal cell. Keep the rows readable as text."""
    def rows(size: int) -> list[str]:
        thumb = art.portrait.resize((size, size), Image.Resampling.LANCZOS)
        pixels = thumb.tobytes().hex()
        stride = size * 6
        return [pixels[i:i + stride] for i in range(0, len(pixels), stride)]

    def monochrome(size: int) -> list[str]:
        # Each braille cell holds two columns of four luminance samples.
        image = art.portrait.convert("L").resize((2 * size, 2 * size), Image.Resampling.LANCZOS)
        dots = ((1, 8), (2, 16), (4, 32), (64, 128))
        def cell(x: int, y: int) -> str:
            bits = sum(dot for dy, pair in enumerate(dots) for dx, dot in enumerate(pair)
                       if image.getpixel((x + dx, y + dy)) >= 112)
            return chr(0x2800 + bits)

        return ["".join(cell(x, y) for x in range(0, image.width, 2)) for y in range(0, image.height, 4)]

    data = {"full": rows(32), "small": rows(16), "fullMono": monochrome(32), "smallMono": monochrome(16)}
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def icon_color(hex_color: str) -> str:
    """Icon Composer colour literal for an opaque sRGB hex colour."""
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return f"srgb:{r:.5f},{g:.5f},{b:.5f},1.00000"


def icon_manifest(art: IconArt) -> str:
    """Use the full portrait in both appearances and luminance for tinted icons."""
    light, dark = art.colors or ("#ffffff", DARK_HEX)

    def layer(name: str) -> dict:
        # No fixed "image-name": actool treats it as the image for every
        # appearance and drops the specializations, so the dark variant would
        # never reach Assets.car.
        return {
            "name": name,
            "image-name-specializations": [
                {"value": f"{name}-light.png"},
                {"appearance": "dark", "value": f"{name}-dark.png"},
            ],
            "glass": False,
            "hidden-specializations": [{"value": False}, {"appearance": "tinted", "value": True}],
        }

    # "tinted" is the single mono annotation behind Clear light/dark and
    # Tinted light/dark: the system reads luminance as visibility and tints it.
    mono = {
        "name": "mono",
        "image-name": "mono.png",
        "glass": True,
        "hidden-specializations": [{"value": True}, {"appearance": "tinted", "value": False}],
    }
    layers = [layer("art"), mono]

    manifest = {
        "fill-specializations": [
            {"value": {"solid": icon_color(light)}},
            {"appearance": "dark", "value": {"solid": icon_color(dark)}},
        ],
        "groups": [{
            "lighting": "individual",
            "specular": False,
            "translucency": {"enabled": False, "value": 0},
            "shadow": {"kind": "none", "opacity": 0},
            "blur-material": None,
            "layers": layers,
        }],
        "supported-platforms": {"squares": "shared"},
    }
    return json.dumps(manifest, indent=2) + "\n"


# ─── rendering ──────────────────────────────────────────────────────────────

def target_bytes(art: IconArt, kind: str, arg: object) -> bytes:
    """Produce the exact bytes for one target. Shared by write + check."""
    if kind in ("svg", "svg_dark", "svg_copy"):
        return svg_icon(art)
    if kind == "icon_manifest":
        return icon_manifest(art).encode("utf-8")
    if kind == "terminal":
        return terminal_art(art)

    buf = io.BytesIO()
    if kind in ("ico", "ico_dark"):
        appearance = "dark" if kind == "ico_dark" else "light"
        frames = [tile_image(art, size, appearance) for size in arg]
        frames[-1].save(buf, "ICO", sizes=[img.size for img in frames], append_images=frames[:-1])
    elif kind in ("icns", "icns_dark"):
        appearance = "mac-dark" if kind == "icns_dark" else "mac-light"
        img = tile_image(art, ICON_CANVAS, appearance)
        frames = [tile_image(art, size, appearance) for size in (32, 64, 128, 256, 512)]
        img.save(buf, "ICNS", append_images=frames)
    else:
        png_target(art, kind, arg).save(buf, "PNG")
    return buf.getvalue()


def png_target(art: IconArt, kind: str, arg: object) -> Image.Image:
    if kind == "wide":
        w, h, tile = arg
        canvas = Image.new("RGBA", (w, h))
        canvas.alpha_composite(tile_image(art, tile), ((w - tile) // 2, (h - tile) // 2))
        return canvas
    if kind == "icon_art":
        return tile_image(art, ICON_CANVAS, f"layer-{arg}")
    if kind == "icon_mono":
        return ImageOps.grayscale(tile_image(art, ICON_CANVAS, "layer-light"))
    appearance = {"png": "light", "png_dark": "dark", "png_mac": "mac-light"}[kind]
    return tile_image(art, arg, appearance)


def build_art(source: Path) -> tuple[IconArt, IconArt]:
    """Only desktop outputs carry build identity. Shared branding stays stable."""
    art = IconArt(source)
    tag = os.environ.get("HERMES_PAYLOAD_TAG", "")
    commit = os.environ.get("HERMES_BUILD_COMMIT", "")
    if commit:
        if tag and not _COMMIT_TAG_RE.fullmatch(tag):
            raise ValueError("Commit builds cannot also select HERMES_PAYLOAD_TAG")
        if not re.fullmatch(r"[a-f0-9]{40}", commit):
            raise ValueError("HERMES_BUILD_COMMIT requires an exact full 40-character SHA")
        return art, IconArt(source, colors=("#e34850", "#4a1117"), commit=commit)
    if _CANARY_TAG_RE.match(tag.strip()):
        return art, IconArt(source, colors=("#f5cc32", "#443808"))
    return art, art


TEXT_KINDS = frozenset({"svg", "svg_dark", "svg_copy", "icon_manifest", "terminal"})


def decoded_frames(data: bytes) -> list[tuple]:
    """Every frame of a PNG/ICO/ICNS as (format, size, mode, palette, transparency, pixels)."""
    im = Image.open(io.BytesIO(data))
    if isinstance(im, IcoImagePlugin.IcoImageFile):
        frames = [im.ico.getimage(size) for size in sorted(im.ico.sizes())]
    elif isinstance(im, IcnsImagePlugin.IcnsImageFile):
        frames = [im.icns.getimage(size) for size in sorted(im.icns.itersizes())]
    else:
        frames = [im]
    return [(im.format, f.size, f.mode, f.getpalette(), f.info.get("transparency"), f.tobytes()) for f in frames]


def write_target(path: Path, kind: str, data: bytes) -> None:
    """Write `data`, unless the file already holds the same decoded image.

    PNG encoders may produce different compressed streams for identical pixels.
    """
    if kind not in TEXT_KINDS and path.is_file():
        old = path.read_bytes()
        try:
            if old == data or decoded_frames(old) == decoded_frames(data):
                return
        except (OSError, ValueError):
            pass  # an unreadable file on disk is replaced; a bad `data` fails verify
    path.write_bytes(data)


def cmd_write(source: Path, out: Path) -> int:
    """Return failure when any target cannot be generated or verified."""
    art, desktop_art = build_art(source)
    written = 0
    failures = 0
    for rel, kind, arg in TARGETS:
        path = out / rel
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            selected = desktop_art if rel.startswith("apps/desktop/") else art
            write_target(path, kind, target_bytes(selected, kind, arg))
            written += 1
        except Exception as exc:
            failures += 1
            print(f"  !! {rel}: FAILED ({exc})")
    print(f"[write] wrote {written}/{len(TARGETS)} files")

    print("\n[verify]")
    for rel, kind, arg in TARGETS:
        path = out / rel
        try:
            if kind in TEXT_KINDS:
                print(f"  {rel}: {path.stat().st_size} bytes {path.suffix}")
                continue
            im = Image.open(path)
            if kind in ("ico", "ico_dark"):
                print(f"  {rel}: ICO {sorted(im.ico.sizes())}")
            elif kind in ("icns", "icns_dark"):
                print(f"  {rel}: ICNS {im.size} (container)")
            else:
                print(f"  {rel}: {im.format} {im.size}")
        except Exception as exc:
            failures += 1
            print(f"  {rel}: VERIFY FAILED ({exc})")

    return int(failures > 0)


def cmd_check(source: Path, out: Path) -> int:
    """Check every output, including individual ICO/ICNS frames and both terminal clients."""
    art, desktop_art = build_art(source)
    problems = []
    for rel, kind, arg in TARGETS:
        try:
            selected = desktop_art if rel.startswith("apps/desktop/") else art
            expected = target_bytes(selected, kind, arg)
            data = (out / rel).read_bytes()
            if data != expected and (kind in TEXT_KINDS or decoded_frames(data) != decoded_frames(expected)):
                problems.append(f"{rel}: stale icon")
            if kind in ("png", "png_dark", "png_mac"):
                with Image.open(io.BytesIO(data)) as image:
                    if image.size != (arg, arg) or image.getchannel("A").getextrema() != (0, 255):
                        problems.append(f"{rel}: unexpected size or missing transparent corners")
            if kind in ("ico", "ico_dark"):
                with Image.open(io.BytesIO(data)) as image:
                    if image.ico.sizes() != {(size, size) for size in arg}:
                        problems.append(f"{rel}: wrong ICO frame sizes")
        except (OSError, ValueError, KeyError) as exc:
            problems.append(f"{rel}: {exc}")

    if not problems:
        print(f"[ok] all {len(TARGETS)} targets generate and pass structural checks")
        return 0

    print(f"[check] {len(problems)} problem(s):")
    for line in problems:
        print(f"  - {line}")
    return 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--out", type=Path, help="Output root (defaults to source for developer builds)")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve()
    out = (args.out or source).resolve()
    command = cmd_check if args.check else cmd_write
    sys.exit(command(source, out))


if __name__ == "__main__":
    main()
