"""Offline tests for MockApp TC_TOKEN_URL defaulting and normalization."""

# third-party
import pytest

# first-party
from tests.mock_app import MockApp

API_PATH = 'https://tc.example.com/api'


class _FakeResponse:
    """Minimal stand-in for requests.Response."""

    status_code = 200

    def json(self):
        """Return a token body."""
        return {'data': 'token-value'}


class _FakeSession:
    """Fake session that records POST calls."""

    def __init__(self):
        self.calls: list[tuple] = []

    def post(self, url, **kwargs):
        """Record the call and return a canned response."""
        self.calls.append((url, kwargs))
        return _FakeResponse()


def _make_app(monkeypatch, session: _FakeSession, token_url: str) -> MockApp:
    """Build a MockApp without running __init__ (avoids writing install.json)."""
    app = object.__new__(MockApp)
    app.tc_api_path = API_PATH
    app.tc_token_url = token_url
    app._service_id = '42'
    monkeypatch.setattr(MockApp, 'session', property(lambda _self: session))
    return app


class TestNormalizeTokenUrl:
    """Test the pure normalization helper."""

    @pytest.mark.parametrize(
        argnames='value,expected',
        argvalues=[
            pytest.param(None, '/internal/token/', id='pass-unset'),
            pytest.param('', '/internal/token/', id='pass-empty'),
            pytest.param('   ', '/internal/token/', id='pass-whitespace'),
            pytest.param('/internal/token', '/internal/token/', id='pass-no-trailing-slash'),
            pytest.param('/internal/token/', '/internal/token/', id='pass-trailing-slash'),
            pytest.param('/internal/token//', '/internal/token/', id='pass-multiple-slashes'),
            pytest.param('/custom/path', '/custom/path/', id='pass-custom-no-slash'),
            pytest.param('/custom/path/', '/custom/path/', id='pass-custom-slash'),
        ],
    )
    def test_normalize_token_url(self, value: str | None, expected: str):
        """Assert the value defaults and ends with exactly one slash."""
        assert MockApp.normalize_token_url(value) == expected


class TestTokenUrlFromEnv:
    """Test that __init__ reads TC_TOKEN_URL from the environment."""

    @pytest.mark.parametrize(
        argnames='env_value,expected',
        argvalues=[
            pytest.param(None, '/internal/token/', id='pass-unset'),
            pytest.param('', '/internal/token/', id='pass-empty'),
            pytest.param('/internal/token', '/internal/token/', id='pass-no-trailing-slash'),
            pytest.param('/internal/token/', '/internal/token/', id='pass-trailing-slash'),
            pytest.param('/custom/tok', '/custom/tok/', id='pass-custom'),
        ],
    )
    def test_init_token_url(self, monkeypatch, tmp_path, env_value: str | None, expected: str):
        """Assert MockApp.tc_token_url is normalized from the environment."""
        monkeypatch.chdir(tmp_path)
        if env_value is None:
            monkeypatch.delenv('TC_TOKEN_URL', raising=False)
        else:
            monkeypatch.setenv('TC_TOKEN_URL', env_value)

        app = MockApp(runtime_level='external')

        assert app.tc_token_url == expected


class TestTokenEndpoints:
    """Test the final api and svc token URLs."""

    @pytest.mark.parametrize(
        argnames='env_value,base',
        argvalues=[
            pytest.param(None, '/internal/token/', id='pass-default'),
            pytest.param('/internal/token', '/internal/token/', id='pass-no-trailing-slash'),
            pytest.param('/internal/token/', '/internal/token/', id='pass-trailing-slash'),
            pytest.param('/custom/tok', '/custom/tok/', id='pass-custom'),
        ],
    )
    def test_token_urls(self, monkeypatch, env_value: str | None, base: str):
        """Assert api and svc tokens post to exactly one slash before api/svc."""
        session = _FakeSession()
        app = _make_app(monkeypatch, session, MockApp.normalize_token_url(env_value))

        assert app.api_token == 'token-value'
        assert app.service_token == 'token-value'

        assert session.calls[0][0] == f'{API_PATH}{base}api'
        assert session.calls[1][0] == f'{API_PATH}{base}svc'
        assert session.calls[1][1]['json'] == {'serviceId': '42'}

    def test_default_urls(self, monkeypatch):
        """Assert the default endpoints are the documented internal token paths."""
        session = _FakeSession()
        app = _make_app(monkeypatch, session, MockApp.normalize_token_url(''))

        _ = app.api_token
        _ = app.service_token

        assert [c[0] for c in session.calls] == [
            'https://tc.example.com/api/internal/token/api',
            'https://tc.example.com/api/internal/token/svc',
        ]
