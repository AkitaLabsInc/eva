#!/usr/bin/env python3
"""Build a self-contained preview from Eva's portrait and the bundled docs fonts."""
import base64
from pathlib import Path
import sys


def build(out: Path) -> None:
    here = Path(__file__).resolve().parent
    fonts = here.parent / "assets/fonts"
    sources = {
        "__PORTRAIT__": (here.parents[3] / "assets/eva-logo.png", "image/png"),
        "__OSWALD__": (fonts / "oswald-300.ttf", "font/ttf"),
        "__MONA__": (fonts / "mona-sans-400.ttf", "font/ttf"),
    }
    html = (here / "card.html").read_text(encoding="utf-8")
    for token, (path, mime) in sources.items():
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        html = html.replace(token, f"data:{mime};base64,{data}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "card.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
