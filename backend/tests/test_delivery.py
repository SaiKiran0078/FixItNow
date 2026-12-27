from dataclasses import replace

from fastapi.testclient import TestClient

from app.config import load_settings
from app.db import Database
from app.main import create_app


def test_compression_caching_and_security_headers(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>")
    (dist / "assets" / "app-abc123.js").write_text("console.log(1);\n" * 500)
    url = f"sqlite:///{tmp_path / 'delivery.db'}"
    settings = replace(load_settings(), client_dist=dist, database_url=url, seed_demo=False)
    with TestClient(create_app(settings, Database(url))) as client:
        asset = client.get("/assets/app-abc123.js", headers={"Accept-Encoding": "gzip"})
        assert asset.headers["content-encoding"] == "gzip"
        assert "immutable" in asset.headers["cache-control"]
        page = client.get("/offer-service")
        assert page.status_code == 200 and page.headers["cache-control"] == "no-cache"
        assert page.headers["permissions-policy"] == "camera=(), microphone=()"
        assert "strict-transport-security" not in page.headers
        assert client.get("https://testserver/how-it-works").headers["strict-transport-security"]
        assert "immutable" not in client.get("/assets/missing.js").headers.get("cache-control", "")
