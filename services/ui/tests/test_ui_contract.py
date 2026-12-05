from pathlib import Path


UI = Path(__file__).resolve().parents[1]


def test_required_user_workspaces_are_present() -> None:
    html = (UI / "index.html").read_text(encoding="utf-8")
    for workspace in (
        "profile-workspace", "validate-workspace", "discover-workspace", "history-workspace"
    ):
        assert f'id="{workspace}"' in html
    assert html.index('src="config.js"') < html.index('src="app.js"')


def test_runtime_api_configuration_and_same_origin_proxy_exist() -> None:
    script = (UI / "app.js").read_text(encoding="utf-8")
    nginx = (UI / "default.conf").read_text(encoding="utf-8")
    assert "IDEA_VALIDATOR_CONFIG?.apiUrl" in script
    assert "location /api/" in nginx
    assert "proxy_pass http://api:8000/" in nginx


def test_untrusted_discover_text_is_escaped_before_rendering() -> None:
    script = (UI / "app.js").read_text(encoding="utf-8")
    assert "escapeHtml(idea.title)" in script
    assert "escapeHtml(idea.description)" in script
