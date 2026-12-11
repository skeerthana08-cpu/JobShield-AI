import pytest


pytestmark = pytest.mark.baseline


# ---------------------------------------------------------------------------
# 11. Image & PDF OCR Extraction (Mocked Tesseract OCR)
# ---------------------------------------------------------------------------

def test_extract_text_requires_auth(client, sample_png_bytes):
    response = client.post(
        "/predictions/extract-text",
        files={"file": ("offer.png", sample_png_bytes, "image/png")},
    )
    assert response.status_code == 403


def test_extract_text_rejects_unsupported_extension(client, student_headers):
    response = client.post(
        "/predictions/extract-text",
        headers=student_headers,
        files={"file": ("notes.txt", b"Software Engineer Intern job text", "text/plain")},
    )
    assert response.status_code == 400
    assert "Only JPG, JPEG, PNG and PDF" in response.json()["detail"]


def test_extract_text_rejects_empty_file(client, student_headers):
    response = client.post(
        "/predictions/extract-text",
        headers=student_headers,
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded file is empty."


def test_extract_text_rejects_oversized_file(client, student_headers):
    oversized = b"a" * (10 * 1024 * 1024 + 1)
    response = client.post(
        "/predictions/extract-text",
        headers=student_headers,
        files={"file": ("big.png", oversized, "image/png")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "File size must be less than 10 MB."


def test_extract_text_from_png_image_with_mocked_ocr(
    client, student_headers, sample_png_bytes, monkeypatch
):
    monkeypatch.setattr(
        "app.api.predictions.pytesseract.image_to_string",
        lambda _img: "Backend Developer Internship at Example Corp. Apply online.",
    )

    response = client.post(
        "/predictions/extract-text",
        headers=student_headers,
        files={"file": ("offer.png", sample_png_bytes, "image/png")},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "offer.png"
    assert "Backend Developer Internship" in data["extracted_text"]


def test_extract_text_from_text_pdf_without_calling_ocr(
    client, student_headers, sample_text_pdf_bytes, monkeypatch
):
    def _fail_if_ocr_called(_img):
        raise AssertionError("OCR should not run when PDF already contains >=20 chars")

    monkeypatch.setattr(
        "app.api.predictions.pytesseract.image_to_string",
        _fail_if_ocr_called,
    )

    response = client.post(
        "/predictions/extract-text",
        headers=student_headers,
        files={"file": ("job.pdf", sample_text_pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    assert "Software Engineer Intern" in response.json()["extracted_text"]


def test_extract_text_from_scanned_pdf_triggers_mocked_ocr(
    client, student_headers, sample_scanned_pdf_bytes, monkeypatch
):
    called = {"count": 0}

    def _fake_ocr(_img):
        called["count"] += 1
        return "Scanned PDF Offer: Junior QA Analyst position with benefits."

    monkeypatch.setattr(
        "app.api.predictions.pytesseract.image_to_string",
        _fake_ocr,
    )

    response = client.post(
        "/predictions/extract-text",
        headers=student_headers,
        files={"file": ("scanned.pdf", sample_scanned_pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    assert called["count"] == 1
    assert "Junior QA Analyst" in response.json()["extracted_text"]


def test_extract_text_too_short_returns_422(
    client, student_headers, sample_png_bytes, monkeypatch
):
    monkeypatch.setattr(
        "app.api.predictions.pytesseract.image_to_string",
        lambda _img: "Too short",
    )

    response = client.post(
        "/predictions/extract-text",
        headers=student_headers,
        files={"file": ("tiny.png", sample_png_bytes, "image/png")},
    )
    assert response.status_code == 422


def test_extract_text_corrupt_image_returns_400(client, student_headers):
    response = client.post(
        "/predictions/extract-text",
        headers=student_headers,
        files={"file": ("corrupt.jpg", b"not-a-real-jpeg", "image/jpeg")},
    )
    assert response.status_code == 400
