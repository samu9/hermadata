import pytest

from hermadata.storage.filenames import (
    content_disposition,
    download_filename,
)


@pytest.mark.parametrize(
    "title,filename,mimetype,expected",
    [
        # generated documents: title has no extension, filename has it
        (
            "Adozione 380260000000000",
            "adozione_380260000000000.pdf",
            "application/pdf",
            "Adozione 380260000000000.pdf",
        ),
        (
            "Variazione",
            "variazione_123.pdf",
            "application/pdf",
            "Variazione.pdf",
        ),
        # title already carries an extension
        ("contratto.pdf", "upload.pdf", "application/pdf", "contratto.pdf"),
        # no title: stored filename as is
        (None, "report.pdf", "application/pdf", "report.pdf"),
        ("  ", "report.pdf", "application/pdf", "report.pdf"),
        # legacy rows stored without extension: guess from mimetype
        ("ingresso", "ingresso_Fido_", "application/pdf", "ingresso.pdf"),
        (None, "ingresso_Fido_", "application/pdf", "ingresso_Fido_.pdf"),
        # unknown mimetype and no extension: leave it alone
        ("Foto", "foto", None, "Foto"),
    ],
)
def test_download_filename(title, filename, mimetype, expected):
    assert download_filename(title, filename, mimetype) == expected


def test_content_disposition_ascii():
    assert content_disposition("Adozione 123.pdf") == (
        'inline; filename="Adozione 123.pdf"; '
        "filename*=UTF-8''Adozione%20123.pdf"
    )


def test_content_disposition_non_ascii_and_quotes():
    value = content_disposition('Città "nord".pdf', "attachment")
    assert value.startswith('attachment; filename="Citta _nord_.pdf"; ')
    assert value.endswith("filename*=UTF-8''Citt%C3%A0%20%22nord%22.pdf")
