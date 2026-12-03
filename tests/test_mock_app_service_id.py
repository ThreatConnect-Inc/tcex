"""Offline tests for MockApp service id resolution (catalog lookup first, env fallback)."""

# third-party
import pytest

# first-party
from tests.mock_app import MockApp

LOWEST_ID_1 = 11
LOWEST_ID_2 = 3


def _app(id_: int, category: str = 'Custom Trigger', deprecated: bool = False) -> dict:
    """Return a small synthetic catalog entry."""
    return {'id': id_, 'name': f'app-{id_}', 'category': category, 'deprecated': deprecated}


class _FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(self, status_code: int = 200, body=None):
        self.status_code = status_code
        self._body = body

    def json(self):
        """Return the body."""
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


class _FakeSession:
    """Fake session that records GET calls."""

    def __init__(self, response=None, exc: Exception | None = None):
        self.response = response
        self.exc = exc
        self.calls: list[tuple] = []

    def get(self, url, **kwargs):
        """Record the call and return the canned response or raise."""
        self.calls.append((url, kwargs))
        if self.exc is not None:
            raise self.exc
        return self.response


def _make_app(monkeypatch, session: _FakeSession) -> MockApp:
    """Build a MockApp without running __init__ (avoids writing install.json)."""
    app = object.__new__(MockApp)
    app.tc_api_path = 'https://tc.example.com/api'
    app._service_id = None
    monkeypatch.setattr(MockApp, 'session', property(lambda _self: session))
    return app


class TestSelectServiceAppId:
    """Test the pure selection function."""

    @pytest.mark.parametrize(
        argnames='apps,expected',
        argvalues=[
            pytest.param(
                [_app(30), _app(10), _app(20)],
                10,
                id='pass-lowest-id',
            ),
            pytest.param(
                [_app(5, deprecated=True), _app(7), _app(9)],
                7,
                id='pass-skip-deprecated',
            ),
            pytest.param(
                [_app(1, category='Playbook'), _app(8)],
                8,
                id='pass-skip-other-category',
            ),
            pytest.param(
                [_app(1, category='Playbook'), _app(2, deprecated=True)],
                None,
                id='fail-no-match',
            ),
            pytest.param([], None, id='fail-empty-list'),
            pytest.param(
                [{'name': 'no-id', 'category': 'Custom Trigger'}, 'junk', _app(4)],
                4,
                id='pass-malformed-entries-ignored',
            ),
        ],
    )
    def test_select_service_app_id(self, apps: list, expected: int | None):
        """Assert the lowest-id non-deprecated Custom Trigger app is selected."""
        assert MockApp.select_service_app_id(apps) == expected


class TestServiceId:
    """Test service_id resolution order and caching."""

    def test_lookup_wins_over_env(self, monkeypatch):
        """Assert the lookup id is used even when TC_TOKEN_SVC_ID is set."""
        monkeypatch.setenv('TC_TOKEN_SVC_ID', '999')
        session = _FakeSession(
            _FakeResponse(200, {'data': [_app(LOWEST_ID_1 + 1), _app(LOWEST_ID_1)]})
        )
        app = _make_app(monkeypatch, session)

        assert app.service_id == LOWEST_ID_1
        assert (
            session.calls[0][0] == 'https://tc.example.com/api/internal/apps/catalog/local/search'
        )
        assert session.calls[0][1] == {'verify': False}

    @pytest.mark.parametrize(
        argnames='session',
        argvalues=[
            pytest.param(_FakeSession(_FakeResponse(500, {})), id='pass-non-200'),
            pytest.param(_FakeSession(exc=ConnectionError('boom')), id='pass-exception'),
            pytest.param(
                _FakeSession(_FakeResponse(200, {'status': 'Success'})), id='pass-no-data'
            ),
            pytest.param(_FakeSession(_FakeResponse(200, {'data': 'x'})), id='pass-data-not-list'),
            pytest.param(
                _FakeSession(_FakeResponse(200, ValueError('bad json'))), id='pass-invalid-json'
            ),
            pytest.param(
                _FakeSession(_FakeResponse(200, {'data': [_app(1, category='Playbook')]})),
                id='pass-no-match',
            ),
        ],
    )
    def test_fallback_to_env(self, monkeypatch, session: _FakeSession):
        """Assert TC_TOKEN_SVC_ID is used when the lookup fails or finds nothing."""
        monkeypatch.setenv('TC_TOKEN_SVC_ID', '999')
        app = _make_app(monkeypatch, session)

        assert app.service_id == '999'

    @pytest.mark.parametrize(
        argnames='session,message',
        argvalues=[
            pytest.param(
                _FakeSession(_FakeResponse(403, {})), 'status code 403', id='fail-non-200'
            ),
            pytest.param(
                _FakeSession(_FakeResponse(200, {'data': [_app(1, deprecated=True)]})),
                'no Custom Trigger app',
                id='fail-no-match',
            ),
            pytest.param(
                _FakeSession(exc=ConnectionError('boom')), 'ConnectionError', id='fail-exception'
            ),
        ],
    )
    def test_error_when_both_missing(self, monkeypatch, session: _FakeSession, message: str):
        """Assert RuntimeError names the lookup problem and the unset variable."""
        monkeypatch.delenv('TC_TOKEN_SVC_ID', raising=False)
        app = _make_app(monkeypatch, session)

        with pytest.raises(RuntimeError) as exc_info:
            _ = app.service_id
        assert message in str(exc_info.value)
        assert 'TC_TOKEN_SVC_ID is unset' in str(exc_info.value)

    def test_result_is_cached(self, monkeypatch):
        """Assert only one catalog request is made across repeated access."""
        session = _FakeSession(_FakeResponse(200, {'data': [_app(LOWEST_ID_2)]}))
        app = _make_app(monkeypatch, session)

        assert app.service_id == LOWEST_ID_2
        assert app.service_id == LOWEST_ID_2
        assert len(session.calls) == 1
