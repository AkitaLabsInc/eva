"""Self-contained Eva artwork for local sign-in pages and session exports."""

import base64
from functools import lru_cache
from pathlib import Path

_ASSETS_DIR = Path(__file__).resolve().parent / "assets"


@lru_cache(maxsize=2)
def render_brand_mark(size: int = 84) -> str:
    """Embed the packaged portrait without a network request or a server-relative URL."""
    try:
        data = (_ASSETS_DIR / "eva.png").read_bytes()
    except OSError:
        return ""
    encoded = base64.b64encode(data).decode("ascii")
    return (
        f'<img src="data:image/png;base64,{encoded}" alt="Eva" '
        f'width="{size:d}" height="{size:d}" draggable="false">'
    )
