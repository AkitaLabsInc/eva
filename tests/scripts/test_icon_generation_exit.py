"""Icon generation reports per-target failures without hiding later targets."""
import importlib.util
import io
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from defusedxml import ElementTree as SafeET
from PIL import Image

from scripts import generate_icons


@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"])
@pytest.mark.parametrize("editor_export", [False, True])
def test_svg_readers_accept_bom_without_rewriting_assets(tmp_path, monkeypatch, bom, editor_export):
    monkeypatch.setitem(sys.modules, "resvg_py", ModuleType("resvg_py"))
    script = Path(__file__).resolve().parents[2] / "scripts/generate_icons.py"
    spec = importlib.util.spec_from_file_location("icon_readers_under_test", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    path = tmp_path / "art.svg"
    element = '<path d="M0 0 L1 1" aria-label="café 東京"/>'
    declaration = '<?xml version="1.0" encoding="UTF-8"?>\n' if editor_export else ""
    namespaces = ' xmlns="http://www.w3.org/2000/svg" xmlns:editor="urn:editor"'
    metadata = '<editor:namedview editor:zoom="1"/>' if editor_export else ""
    document = f'<svg{namespaces} viewBox="0 0 20 30">{metadata}{element}</svg>'
    raw = bom + (declaration + document).encode("utf-8")
    path.write_bytes(raw)
    art = SimpleNamespace(backgrounds=tmp_path, colors=None)
    inner, width, height = module.background_inner(art, path.name)
    composed = SafeET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{inner}</svg>')
    assert (width, height) == (20, 30)
    assert [ET.tostring(child) for child in composed] == [
        ET.tostring(child) for child in SafeET.fromstring(document)
    ]
    assert path.read_bytes() == raw
    path.write_bytes(bom + b"<svg/>")
    with pytest.raises(AssertionError, match="viewBox"):
        module.background_inner(art, path.name)


@pytest.mark.parametrize("failure", [None, "render", "directory", "verify"])
def test_write_status_includes_every_target(tmp_path, monkeypatch, capsys, failure):
    # The renderer is build-only. This test injects failures at its byte boundary.
    monkeypatch.setitem(sys.modules, "resvg_py", ModuleType("resvg_py"))
    script = Path(__file__).resolve().parents[2] / "scripts" / "generate_icons.py"
    spec = importlib.util.spec_from_file_location("icon_generator_under_test", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = tmp_path / "immutable source"
    source.mkdir()
    monkeypatch.setattr(module, "IconArt", lambda root: root)
    monkeypatch.setattr(sys, "argv", [str(script), "--source", str(source), "--out", str(tmp_path)])

    image = io.BytesIO()
    Image.new("RGBA", (2, 2), (0, 0, 0, 0)).save(image, "PNG")
    good_bytes = image.getvalue()
    first = "blocked/icon.png" if failure == "directory" else "first.png"
    if failure == "directory":
        (tmp_path / "blocked").write_text("not a directory", encoding="utf-8")
    monkeypatch.setattr(module, "TARGETS", [(first, "png", "first"), ("last.png", "png", "last")])

    def target_bytes(art, kind, target):
        assert art == source
        assert not list(source.iterdir())
        if target == "first":
            if failure == "render":
                raise RuntimeError("injected render failure")
            if failure == "verify":
                return b"not an image"
        return good_bytes

    monkeypatch.setattr(module, "target_bytes", target_bytes)
    code = 0
    try:
        module.main()
    except SystemExit as stopped:
        code = stopped.code
    assert bool(code) is (failure is not None)
    assert (tmp_path / "last.png").read_bytes() == good_bytes
    output = capsys.readouterr().out
    assert "last.png: PNG (2, 2)" in output
    assert ("FAILED" in output) is (failure is not None)


@pytest.mark.parametrize("platform,offset", [("", 0), ("mac-", 100)])
@pytest.mark.parametrize("appearance", ["light", "dark"])
def test_portrait_preserves_the_face_inside_the_platform_mask(platform, offset, appearance):
    source = Path(__file__).resolve().parents[2]
    art = generate_icons.IconArt(source)
    tile = generate_icons.tile_image(art, 1024, platform + appearance)
    assert tile.getpixel((0, 0))[3] == 0
    assert tile.getchannel("A").getbbox() == (offset, offset, 1024 - offset, 1024 - offset)
    extent = 1024 - 2 * offset
    with Image.open(source / "assets/eva-logo.png") as master:
        expected = master.convert("RGB").resize((extent, extent), Image.Resampling.LANCZOS)
    center = expected.crop((256 - offset, 256 - offset, 768 - offset, 768 - offset))
    assert tile.crop((256, 256, 768, 768)).convert("RGB") == center


def test_commit_badge_preserves_the_face_and_mask():
    source = Path(__file__).resolve().parents[2]
    colors = ("#e34850", "#4a1117")
    plain = generate_icons.tile_image(generate_icons.IconArt(source, colors=colors), 256)
    marked = generate_icons.tile_image(generate_icons.IconArt(source, colors=colors, commit="0123456"), 256)
    assert plain != marked
    assert plain.getchannel("A") == marked.getchannel("A")
    assert plain.crop((64, 64, 192, 192)) == marked.crop((64, 64, 192, 192))


@pytest.mark.parametrize("key,size", [("full", 32), ("small", 16)])
def test_terminal_portraits_match_the_master_and_fit_the_same_cells_in_mono(key, size):
    art = generate_icons.IconArt(Path(__file__).resolve().parents[2])
    data = json.loads(generate_icons.terminal_art(art))
    pixels = bytes.fromhex("".join(data[key]))
    assert pixels == art.portrait.resize((size, size), Image.Resampling.LANCZOS).tobytes()
    assert len(data[key + "Mono"]) == size // 2
    assert all(len(row) == size for row in data[key + "Mono"])


@pytest.mark.parametrize("fmt", ["PNG", "ICO"])
def test_rewrite_keeps_committed_bytes_when_only_the_encoding_differs(tmp_path, monkeypatch, fmt):
    # Pillow's deflate may encode the same pixels as a different stream on another run;
    # the committed file must survive that, and still be replaced when the image changes.
    monkeypatch.setitem(sys.modules, "resvg_py", ModuleType("resvg_py"))
    script = Path(__file__).resolve().parents[2] / "scripts" / "generate_icons.py"
    spec = importlib.util.spec_from_file_location("icon_rewrite_under_test", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "IconArt", lambda root: root)
    monkeypatch.setattr(sys, "argv", [str(script), "--source", str(tmp_path), "--out", str(tmp_path)])

    def encode(color, level):
        image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        image.paste(color, (8, 8, 56, 56))
        buf = io.BytesIO()
        extra = {"sizes": [(16, 16), (64, 64)]} if fmt == "ICO" else {}
        image.save(buf, fmt, compress_level=level, **extra)
        return buf.getvalue()

    committed, reencoded = encode((200, 10, 10, 255), 9), encode((200, 10, 10, 255), 1)
    changed = encode((10, 200, 10, 255), 1)
    assert committed != reencoded
    rel = f"icon.{fmt.lower()}"
    (tmp_path / rel).write_bytes(committed)
    produced = {"data": reencoded}
    monkeypatch.setattr(module, "TARGETS", [(rel, "png", None)])
    monkeypatch.setattr(module, "target_bytes", lambda art, kind, arg: produced["data"])
    with pytest.raises(SystemExit) as stopped:
        module.main()
    assert stopped.value.code == 0
    assert (tmp_path / rel).read_bytes() == committed
    produced["data"] = changed
    with pytest.raises(SystemExit):
        module.main()
    assert (tmp_path / rel).read_bytes() == changed


@pytest.mark.parametrize("fmt", ["ICO", "ICNS"])
def test_rewrite_replaces_a_container_whose_smaller_frame_changed(tmp_path, monkeypatch, fmt):
    monkeypatch.setitem(sys.modules, "resvg_py", ModuleType("resvg_py"))
    script = Path(__file__).resolve().parents[2] / "scripts" / "generate_icons.py"
    spec = importlib.util.spec_from_file_location("icon_frames_under_test", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def encode(small_color):
        large = Image.new("RGBA", (64, 64), (200, 10, 10, 255))
        buf = io.BytesIO()
        if fmt == "ICO":
            small = Image.new("RGBA", (16, 16), small_color)
            large.save(buf, "ICO", sizes=[(16, 16), (64, 64)], append_images=[small])
        else:
            # ICNS takes an appended image for the entry of the same pixel size (16@2x).
            large.save(buf, "ICNS", append_images=[Image.new("RGBA", (32, 32), small_color)])
        return buf.getvalue()

    committed, changed = encode((200, 10, 10, 255)), encode((10, 200, 10, 255))
    assert module.decoded_frames(committed)[-1] == module.decoded_frames(changed)[-1]
    assert committed != changed
    path = tmp_path / f"icon.{fmt.lower()}"
    path.write_bytes(committed)
    module.write_target(path, fmt.lower(), changed)
    assert path.read_bytes() == changed
