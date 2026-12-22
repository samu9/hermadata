from io import BytesIO

from PIL import Image, ImageOps


def make_thumbnail(data: bytes) -> bytes:
    """Return a small, correctly oriented preview without changing the upload."""
    try:
        with Image.open(BytesIO(data)) as image:
            if image.width * image.height > 50_000_000:
                raise ValueError("Image too large")
            image.thumbnail((128, 128))
            preview = ImageOps.exif_transpose(image).convert("RGB")
            output = BytesIO()
            preview.save(output, "JPEG", quality=85)
            return output.getvalue()
    except (OSError, Image.DecompressionBombError, SyntaxError) as exc:
        raise ValueError("Invalid image") from exc
