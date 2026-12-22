from io import BytesIO

import pytest
from PIL import Image

from hermadata.thumbnails import make_thumbnail


def test_thumbnail_resizes_and_orients():
    source = BytesIO()
    photo = Image.new("RGB", (800, 400))
    exif = Image.Exif()
    exif[274] = 6
    photo.save(source, "JPEG", exif=exif)
    with Image.open(BytesIO(make_thumbnail(source.getvalue()))) as preview:
        assert preview.format == "JPEG"
        assert preview.size == (64, 128)


def test_invalid_thumbnail():
    with pytest.raises(ValueError):
        make_thumbnail(b"invalid image")
