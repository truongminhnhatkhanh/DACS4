from __future__ import annotations

import io
import tkinter as tk
from pathlib import Path
from typing import Any, Optional, Protocol

from PIL import Image, ImageDraw, ImageTk


class _MediaFetcher(Protocol):
    def fetch_media_bytes(self, asset_path: str) -> Optional[bytes]: ...


SHARED_DIR = Path(__file__).resolve().parent
DESKTOP_PNG_DIR = (SHARED_DIR / "desktop_png").resolve()
SERVER_STATIC_IMAGES_DIR = (SHARED_DIR.parent / "server" / "static" / "images").resolve()


def resolve_preset_png_path(asset_path: str) -> Optional[Path]:
    """Map '/images/avatars/foo.svg' or '/images/posts/bar.svg' to shared desktop PNGs safely."""
    clean = str(asset_path or "").split("?", 1)[0].strip()
    if not clean:
        return None
    rel = clean.lstrip("/")
    if rel.startswith("images/"):
        rel = rel[len("images/"):]
    else:
        return None

    p = Path(rel)
    if p.parts and p.parts[0] in ("avatars", "posts"):
        candidate = (DESKTOP_PNG_DIR / p.parts[0] / f"{p.stem}.png").resolve()
        try:
            candidate.relative_to(DESKTOP_PNG_DIR)
            if candidate.is_file():
                return candidate
        except ValueError:
            return None

    if SERVER_STATIC_IMAGES_DIR.is_dir():
        local_file = (SERVER_STATIC_IMAGES_DIR / rel).resolve()
        try:
            local_file.relative_to(SERVER_STATIC_IMAGES_DIR)
        except ValueError:
            return None
        if local_file.is_file() and local_file.suffix.lower() != ".svg":
            return local_file
    return None


def load_image_bytes(asset_path: str, tcp_client: Optional[_MediaFetcher] = None) -> Optional[bytes]:
    """Thread-safe byte loader: resolves local preset PNGs or fetches via TCP."""
    if not asset_path:
        return None
    preset = resolve_preset_png_path(asset_path)
    if preset:
        return preset.read_bytes()
    if tcp_client is not None:
        return tcp_client.fetch_media_bytes(asset_path)
    return None


def _make_circular(img: Image.Image) -> Image.Image:
    rgba = img.convert("RGBA")
    mask = Image.new("L", rgba.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, rgba.size[0], rgba.size[1]), fill=255)
    out = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
    out.paste(rgba, (0, 0), mask)
    return out


def load_pil_image(
    asset_path: str,
    size: tuple[int, int],
    tcp_client: Optional[_MediaFetcher] = None,
    circle: bool = False,
) -> Optional[Image.Image]:
    """Thread-safe image fetch, decode, and resize returning a PIL.Image.Image (no Tcl calls)."""
    raw = load_image_bytes(asset_path, tcp_client=tcp_client)
    if not raw:
        return None
    try:
        with Image.open(io.BytesIO(raw)) as src:
            img = src.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
        if circle:
            img = _make_circular(img)
        return img
    except Exception:
        return None


def pil_to_photo_image(
    pil_img: Optional[Image.Image],
    master: Optional[tk.Misc] = None,
    cache_key: Optional[tuple[Any, ...]] = None,
    photo_cache: Optional[dict[Any, ImageTk.PhotoImage]] = None,
) -> Optional[ImageTk.PhotoImage]:
    """Must be called ONLY on the Tkinter main thread to instantiate PhotoImage safely."""
    if pil_img is None:
        return None
    if photo_cache is not None and cache_key is not None and cache_key in photo_cache:
        return photo_cache[cache_key]
    try:
        photo = ImageTk.PhotoImage(pil_img, master=master)
        if photo_cache is not None and cache_key is not None:
            if len(photo_cache) > 250:
                photo_cache.clear()
            photo_cache[cache_key] = photo
        return photo
    except Exception:
        return None


def load_photo_image(
    asset_path: str,
    size: tuple[int, int],
    tcp_client: Optional[_MediaFetcher] = None,
    circle: bool = False,
    master: Optional[tk.Misc] = None,
    photo_cache: Optional[dict[Any, ImageTk.PhotoImage]] = None,
) -> Optional[ImageTk.PhotoImage]:
    """Synchronous main-thread convenience wrapper (do not call from background worker threads)."""
    if not asset_path:
        return None
    key = (asset_path, size, circle)
    if photo_cache is not None and key in photo_cache:
        return photo_cache[key]
    pil_img = load_pil_image(asset_path, size, tcp_client=tcp_client, circle=circle)
    return pil_to_photo_image(pil_img, master=master, cache_key=key, photo_cache=photo_cache)
