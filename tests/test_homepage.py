"""The homepage is public and the existing builder still owns its session."""
import sqlite3

from fastapi.testclient import TestClient

from myflow.app import create_app


def test_homepage_keeps_public_reads_outside_builder_sessions(tmp_path, monkeypatch):
    monkeypatch.setenv("MYFLOW_ENV", "development")
    monkeypatch.setenv("MYFLOW_LIVE_ENABLED", "0")
    database = tmp_path / "homepage.sqlite"
    with TestClient(create_app(database)) as client:
        for path in (
            "/", "/?utm_source=example", "/home/home.js", "/home/example.mjs",
            "/home/chapters.js", "/home/chapters.css", "/auth/sfx/paper.wav",
            "/home/samples.json", "/home/microphone.webp", "/mosaic/mosaic.js",
            "/mosaic/cursors/pointer.png", "/brand.svg",
        ):
            response = client.get(path)
            assert response.status_code == 200
            assert "set-cookie" not in response.headers
            assert "microphone=()" in response.headers["permissions-policy"]
        home = client.get("/").text
        assert 'href="/app"' in home
        assert "Workflow studio" not in home
        assert "data-stage" in home and home.count("data-page=") == 5
        assert 'href="/home/chapters.css"' in home

        with sqlite3.connect(database) as db:
            for table in ("workflows", "runs", "credits", "live_requests"):
                assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0

        for path in ("/app", "/app/", "/index.html", "/?workflow=example&view=edit"):
            response = client.get(path, follow_redirects=False)
            assert response.status_code == 303
            assert response.headers["location"] == "/auth"
        assert client.get("/auth").status_code == 200
        assert client.get("/api/credits").status_code == 401
        assert "myflow" not in client.cookies
