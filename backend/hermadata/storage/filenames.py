import mimetypes
import os
import unicodedata
from urllib.parse import quote


def download_filename(
    title: str | None, filename: str, mimetype: str | None
) -> str:
    """Name to give a document when the browser saves it.

    Prefers the document title, which is human readable but carries no
    extension: the extension is taken from the stored filename, or guessed
    from the mimetype when the filename has none either.
    """
    name = (title or "").strip() or filename
    if os.path.splitext(name)[1]:
        return name

    ext = os.path.splitext(filename)[1]
    if not ext and mimetype:
        ext = mimetypes.guess_extension(mimetype) or ""
    return name + ext


def content_disposition(filename: str, disposition: str = "inline") -> str:
    """Content-Disposition header value safe for non-ASCII filenames.

    Sends an ASCII fallback in ``filename`` and the exact name in
    ``filename*`` (RFC 6266 / RFC 5987).
    """
    ascii_name = (
        unicodedata.normalize("NFKD", filename)
        .encode("ascii", "ignore")
        .decode("ascii")
        .replace("\\", "_")
        .replace('"', "_")
    )
    return (
        f'{disposition}; filename="{ascii_name}"; '
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )
