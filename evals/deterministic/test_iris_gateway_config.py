from pathlib import Path


def test_iris_proxy_uses_tls_auth_and_only_forwards_phone_routes():
    config = (Path(__file__).resolve().parents[2]
              / "deploy/iris/Caddyfile.example").read_text(encoding="utf-8")

    assert "admin off" in config
    assert "auto_https disable_redirects" in config
    assert "tls internal" in config
    assert "basic_auth" in config
    assert "reverse_proxy 127.0.0.1:7777" in config
    assert "/iris/admin" not in config
    assert "/api/iris/permissions" not in config
    assert "/api/iris/pronunciations" not in config
    assert 'respond "Not found" 404' in config


def test_iris_pages_load_local_design_fonts_through_the_phone_proxy():
    root = Path(__file__).resolve().parents[2]
    config = (root / "deploy/iris/Caddyfile.example").read_text(encoding="utf-8")

    for page in ("iris.html", "iris-admin.html"):
        html = (root / "waku/ops/static" / page).read_text(encoding="utf-8")
        assert '/static/design/fonts.css' in html
    assert "/static/design/fonts.css" in config
    assert "/static/fonts/*" in config


def test_phone_page_has_no_dashboard_or_admin_navigation():
    page = (Path(__file__).resolve().parents[2]
            / "waku/ops/static/iris.html").read_text(encoding="utf-8")

    assert 'href="/iris/admin"' not in page
    assert 'href="/"' not in page
