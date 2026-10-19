"""Read-only, bounded thumbnails of the authenticated account's canonical photo."""
from __future__ import annotations

import base64
import io
from pathlib import Path
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError


def profile_photo_thumbnail(stored_path: str | None, upload_roots: list[str]) -> dict:
    if not stored_path or not stored_path.strip():
        return {"available": False, "mime_type": None, "image_base64": None}
    normalized = stored_path.strip().replace("\\", "/").lstrip("/")
    if normalized.startswith("static/"):
        normalized = normalized[7:]
    if not normalized.startswith("uploads/"):
        raise ValueError("Profile photo unavailable")
    relative = Path(normalized[8:])
    if relative.is_absolute() or ".." in relative.parts or ":" in str(relative):
        raise ValueError("Profile photo unavailable")
    file_found = False
    for storage_root in upload_roots:
        root = Path(storage_root).resolve()
        candidate = (root / relative).resolve()
        if not candidate.is_relative_to(root) or not candidate.is_file():
            continue
        file_found = True
        try:
            with candidate.open("rb") as source:
                raw = source.read(10 * 1024 * 1024 + 1)
            if len(raw) > 10 * 1024 * 1024:
                raise ValueError("Profile photo unavailable")
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(raw)) as original:
                    if original.format not in {"JPEG", "PNG", "WEBP"} or original.width * original.height > 20_000_000:
                        raise ValueError("Profile photo unavailable")
                    photo = ImageOps.exif_transpose(original)
                    photo.thumbnail((256, 256))
                    # Re-encode pixels without EXIF/GPS or other original metadata.
                    clean = Image.new("RGB", photo.size, "white")
                    rgba = photo.convert("RGBA")
                    clean.paste(rgba, mask=rgba.getchannel("A"))
                    output = io.BytesIO()
                    clean.save(output, format="JPEG", quality=85)
            thumbnail = output.getvalue()
            if len(thumbnail) > 128 * 1024:
                raise ValueError("Profile photo unavailable")
            return {"available": True, "mime_type": "image/jpeg",
                    "image_base64": base64.b64encode(thumbnail).decode("ascii")}
        except (OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
            raise ValueError("Profile photo unavailable") from exc
    if not file_found:
        return {"available": False, "mime_type": None, "image_base64": None}
    raise ValueError("Profile photo unavailable")
