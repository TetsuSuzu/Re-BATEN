import base64

import pytest
from fastapi.testclient import TestClient

from app import image, main
from app.presets import DEFAULT_PENCIL

PNG = b"\x89PNG\r\n\x1a\nfake"


def _ok(body):
    assert body["output_format"] == "jpeg"
    return {"images": [base64.b64encode(PNG).decode()], "finish_reasons": [None]}


def test_generate_image_returns_bytes():
    assert image.generate_image(DEFAULT_PENCIL, invoke=_ok) == PNG


def test_generate_image_filtered_raises():
    filtered = lambda body: {"images": [], "finish_reasons": ["Filter reason: prompt"]}
    with pytest.raises(image.ImageGenerationError):
        image.generate_image(DEFAULT_PENCIL, invoke=filtered)


def test_generate_image_api_error_raises():
    def boom(body):
        raise RuntimeError("AccessDeniedException")

    with pytest.raises(image.ImageGenerationError):
        image.generate_image(DEFAULT_PENCIL, invoke=boom)


def test_image_endpoint(monkeypatch):
    monkeypatch.setattr(image, "generate_image", lambda pencil, invoke=None, theme=None: PNG)
    client = TestClient(main.app)
    main._save_pencil("abc", DEFAULT_PENCIL)
    res = client.post("/api/battle-pencils/abc/image")
    assert res.status_code == 200
    assert res.json()["image"].startswith("data:image/jpeg;base64,")


def test_image_endpoint_404_and_502(monkeypatch):
    client = TestClient(main.app)
    assert client.post("/api/battle-pencils/none/image").status_code == 404

    def fail(pencil, invoke=None, theme=None):
        raise image.ImageGenerationError("x")

    monkeypatch.setattr(image, "generate_image", fail)
    main._save_pencil("abc", DEFAULT_PENCIL)
    assert client.post("/api/battle-pencils/abc/image").status_code == 502
