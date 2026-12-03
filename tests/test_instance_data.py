"""Test the shared instance_data helper using a stub session (no live calls)."""

# standard library
from typing import Any

# third-party
import pytest
import requests
from _pytest.monkeypatch import MonkeyPatch

# first-party
from tests.instance_data import (
    OUTCOME_ABSENT,
    OUTCOME_FORBIDDEN,
    OUTCOME_FOUND,
    OUTCOME_NO_CREDENTIALS,
    TEST_LABEL,
    InstanceData,
    InstanceDataError,
    User,
    tql_escape,
)

OWNER_ID = 7
GROUP_ID = 9

ENV_VARS = (
    'TC_TEST_OWNER',
    'TC_OWNER',
    'TC_TEST_USER',
    'TC_TEST_USER_2',
    'TC_TEST_USER_GROUP',
    'TC_API_PATH',
    'TC_API_ACCESS_ID',
    'TC_API_SECRET_KEY',
)


class StubResponse:
    """Minimal response."""

    def __init__(self, status_code: int = 200, body: Any = None):
        """Initialize instance."""
        self.status_code = status_code
        self._body = body

    def json(self) -> Any:
        """Return body."""
        if self._body is None:
            msg = 'no body'
            raise ValueError(msg)
        return self._body


class StubSession:
    """Stub session routing by URL suffix; records calls."""

    def __init__(self, routes: dict[str, Any]):
        """Initialize instance."""
        self.routes = routes
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, url: str, params: dict[str, Any] | None = None, timeout: int = 0):  # noqa: ARG002
        """Return the routed response or raise the routed exception."""
        self.calls.append((url, params or {}))
        for suffix, result in self.routes.items():
            if url.endswith(suffix):
                if isinstance(result, Exception):
                    raise result
                return result
        msg = f'unrouted url {url}'
        raise AssertionError(msg)


def _user_row(id_: int, name: str, **kwargs) -> dict[str, Any]:
    row = {
        'id': id_,
        'userName': name,
        'firstName': f'First{id_}',
        'lastName': f'Last{id_}',
        'disabled': False,
        'systemRole': 'Standard User',
        'ownerRoles': {'TCI': 'Owner'},
    }
    row.update(kwargs)
    return row


USERS_OK = StubResponse(
    200,
    {
        'data': [
            _user_row(1, 'disabled-user', disabled=True),
            _user_row(2, 'api-user', systemRole='Api User'),
            _user_row(3, 'other-owner', ownerRoles={'Other': 'Owner'}),
            _user_row(4, 'alice'),
            _user_row(5, 'bob'),
        ]
    },
)
OWNERS_OK = StubResponse(200, {'data': {'owner': [{'id': 7, 'name': 'TCI'}]}})
GROUPS_OK = StubResponse(200, {'data': [{'id': 9, 'name': 'Group A'}]})
EMPTY = StubResponse(200, {'data': []})


def _routes(**kwargs) -> dict[str, Any]:
    base = {
        '/v3/security/users': USERS_OK,
        '/v3/security/userGroups': GROUPS_OK,
        '/v2/owners': OWNERS_OK,
    }
    base.update(kwargs)
    return base


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: MonkeyPatch):
    """Remove every variable the helper reads."""
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def _data(routes: dict[str, Any]) -> tuple[InstanceData, StubSession]:
    session = StubSession(routes)
    return InstanceData(session=session, base_url='https://tc.example/api'), session


class TestDiscovery:
    """Discovery filters and ordering."""

    @staticmethod
    def test_discovery_filters_and_distinct_users():
        """Skip disabled, API-only and non-owner users; user and second_user are distinct."""
        data, session = _data(_routes())
        assert data.user == User('alice', 4, 'First4', 'Last4')
        assert data.second_user is not None
        assert data.second_user.user_name == 'bob'
        assert data.outcome('user') == OUTCOME_FOUND
        assert data.outcome('second_user') == OUTCOME_FOUND
        user_calls = [c for c in session.calls if c[0].endswith('/v3/security/users')]
        assert len(user_calls) == 1  # one discovery pass, cached
        assert user_calls[0][1]['sort'] == 'id'
        assert user_calls[0][1]['resultLimit'] > 0

    @staticmethod
    def test_assignee_payload_uses_user_name_key():
        """The API accepts userName; user_name returns 400."""
        assert User('alice', 4).assignee_payload() == {
            'type': 'User',
            'data': {'userName': 'alice'},
        }

    @staticmethod
    def test_single_candidate_second_user_absent():
        """Only one usable user leaves second_user absent."""
        body = StubResponse(200, {'data': [_user_row(4, 'alice')]})
        data, _ = _data(_routes(**{'/v3/security/users': body}))
        assert data.user is not None
        assert data.second_user is None
        assert data.outcome('second_user') == OUTCOME_ABSENT

    @staticmethod
    def test_owner_found_and_user_group():
        """Owner id is looked up by name; group is the first by id."""
        data, _ = _data(_routes())
        assert data.owner.name == 'TCI'
        assert data.owner.id == OWNER_ID
        assert data.user_group is not None
        assert data.user_group.name == 'Group A'
        assert TEST_LABEL == 'TcEx Testing'

    @staticmethod
    def test_ownerroles_list_shape_accepted():
        """A list-shaped ownerRoles value is tolerated."""
        row = _user_row(4, 'alice', ownerRoles=[{'ownerName': 'TCI'}])
        data, _ = _data(_routes(**{'/v3/security/users': StubResponse(200, {'data': [row]})}))
        assert data.user is not None


class TestOwnerName:
    """Owner name precedence."""

    @staticmethod
    @pytest.mark.parametrize(
        argnames='env,expected',
        argvalues=[
            pytest.param({}, 'TCI', id='default-tci'),
            pytest.param({'TC_OWNER': 'FromTcOwner'}, 'FromTcOwner', id='tc-owner'),
            pytest.param(
                {'TC_OWNER': 'FromTcOwner', 'TC_TEST_OWNER': 'FromTestOwner'},
                'FromTestOwner',
                id='tc-test-owner-wins',
            ),
        ],
    )
    def test_owner_name_precedence(monkeypatch: MonkeyPatch, env: dict, expected: str):
        """TC_TEST_OWNER > TC_OWNER > 'TCI'."""
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        data, _ = _data(_routes())
        assert data.owner_name == expected
        assert data.resolve('{owner}') == expected

    @staticmethod
    def test_owner_not_found_skips(monkeypatch: MonkeyPatch):
        """An owner that is not on the instance has no id and require_owner skips."""
        monkeypatch.setenv('TC_TEST_OWNER', 'Nope')
        data, _ = _data(_routes())
        assert data.owner.id is None
        assert data.outcome('owner') == OUTCOME_ABSENT
        with pytest.raises(pytest.skip.Exception, match='TC_TEST_OWNER'):
            data.require_owner()


class TestOverrides:
    """Environment overrides."""

    @staticmethod
    def test_override_user_uses_lookup_with_escaped_quote(monkeypatch: MonkeyPatch):
        """An override containing a quote is escaped and goes through the single lookup."""
        monkeypatch.setenv('TC_TEST_USER', "o'brien")
        found = StubResponse(200, {'data': [_user_row(11, "o'brien")]})
        data, session = _data(_routes(**{'/v3/security/users': found}))
        assert data.user is not None
        assert data.user.user_name == "o'brien"
        tql = session.calls[0][1]['tql']
        assert tql == "userName EQ 'o\\'brien'"
        assert tql_escape("a'b\\c") == "a\\'b\\\\c"

    @staticmethod
    @pytest.mark.parametrize(
        argnames='env_var,entity,env_value',
        argvalues=[
            pytest.param('TC_TEST_USER', 'user', 'ghost', id='user-override-no-match'),
            pytest.param('TC_TEST_USER_2', 'second_user', 'ghost', id='user2-override-no-match'),
            pytest.param('TC_TEST_USER_GROUP', 'user_group', 'ghost', id='group-override-no-match'),
        ],
    )
    def test_override_matching_nothing_is_absent(
        monkeypatch: MonkeyPatch, env_var: str, entity: str, env_value: str
    ):
        """Zero rows from an override means absent, and require_* skips naming the variable."""
        monkeypatch.setenv(env_var, env_value)
        data, _ = _data(
            _routes(
                **{
                    '/v3/security/userGroups': EMPTY,
                    '/v3/security/users': StubResponse(200, {'data': []}),
                }
            )
        )
        if entity == 'user_group':
            assert data.user_group is None
        else:
            assert getattr(data, entity) is None
        assert data.outcome(entity) == OUTCOME_ABSENT
        require = {
            'user': data.require_user,
            'second_user': data.require_second_user,
            'user_group': data.require_user_group,
        }[entity]
        with pytest.raises(pytest.skip.Exception, match=env_var):
            require()

    @staticmethod
    def test_group_override_found(monkeypatch: MonkeyPatch):
        """Group override looks up by name."""
        monkeypatch.setenv('TC_TEST_USER_GROUP', 'Group A')
        data, session = _data(_routes())
        assert data.require_user_group().id == GROUP_ID
        assert session.calls[0][1]['tql'] == "name EQ 'Group A'"

    @staticmethod
    def test_second_user_override_same_as_user_is_absent(monkeypatch: MonkeyPatch):
        """TC_TEST_USER_2 resolving to the same user as the first is not distinct."""
        monkeypatch.setenv('TC_TEST_USER', 'alice')
        monkeypatch.setenv('TC_TEST_USER_2', 'alice')
        one = StubResponse(200, {'data': [_user_row(4, 'alice')]})
        data, _ = _data(_routes(**{'/v3/security/users': one}))
        assert data.user is not None
        assert data.second_user is None


class TestErrors:
    """Skip-vs-raise behavior."""

    @staticmethod
    def test_200_empty_is_absent_and_skips():
        """An empty result skips with the outcome."""
        data, _ = _data(_routes(**{'/v3/security/userGroups': EMPTY}))
        assert data.user_group is None
        with pytest.raises(pytest.skip.Exception, match='absent') as exc:
            data.require_user_group()
        assert 'TC_TEST_USER_GROUP' in str(exc.value)

    @staticmethod
    def test_403_is_skip_with_status():
        """403 on discovery is a permission outcome and skips."""
        data, _ = _data(
            _routes(
                **{
                    '/v3/security/users': StubResponse(403, {}),
                    '/v3/security/userGroups': StubResponse(403, {}),
                }
            )
        )
        assert data.outcome('user') == OUTCOME_FORBIDDEN
        with pytest.raises(pytest.skip.Exception, match='403 forbidden') as exc:
            data.require_user()
        assert 'TC_TEST_USER' in str(exc.value)
        with pytest.raises(pytest.skip.Exception, match='403 forbidden'):
            data.require_user_group()

    @staticmethod
    @pytest.mark.parametrize(
        argnames='result,match',
        argvalues=[
            pytest.param(StubResponse(401, {}), 'HTTP 401', id='unauthorized'),
            pytest.param(StubResponse(500, {}), 'HTTP 500', id='server-error'),
            pytest.param(StubResponse(503, {}), 'HTTP 503', id='unavailable'),
            pytest.param(requests.Timeout('slow'), 'Timeout', id='timeout'),
            pytest.param(requests.ConnectionError('down'), 'ConnectionError', id='connection'),
        ],
    )
    def test_hard_errors_raise(result: Any, match: str):
        """401, 5xx and timeouts raise from the accessor (not skip), repeatedly and cached."""
        data, session = _data(_routes(**{'/v3/security/users': result}))
        with pytest.raises(InstanceDataError, match=match):
            data.require_user()
        with pytest.raises(InstanceDataError, match=match):
            _ = data.second_user
        assert len([c for c in session.calls if 'users' in c[0]]) == 1

    @staticmethod
    def test_owner_401_raises():
        """Owner lookup 401 raises."""
        data, _ = _data(_routes(**{'/v2/owners': StubResponse(401, {})}))
        with pytest.raises(InstanceDataError, match='HTTP 401'):
            _ = data.owner
        # name-only access stays network-free and safe
        assert data.owner_name == 'TCI'

    @staticmethod
    def test_error_message_has_no_credentials(monkeypatch: MonkeyPatch):
        """Messages never contain credential values."""
        monkeypatch.setenv('TC_API_SECRET_KEY', 'super-secret-value')
        data, _ = _data(_routes(**{'/v3/security/users': StubResponse(500, {})}))
        with pytest.raises(InstanceDataError) as exc:
            data.require_user()
        assert 'super-secret-value' not in str(exc.value)


class TestResolve:
    """Template substitution."""

    @staticmethod
    @pytest.mark.parametrize(
        argnames='template,expected',
        argvalues=[
            pytest.param('plain', 'plain', id='no-placeholders'),
            pytest.param('{owner}/{owner}', 'TCI/TCI', id='owner-repeated'),
            pytest.param('{user}', 'alice', id='user'),
            pytest.param('{user_2}', 'bob', id='user-2'),
            pytest.param('{user_group}', 'Group A', id='user-group'),
            pytest.param('{owner}:{user}:{user_2}:{user_group}', 'TCI:alice:bob:Group A', id='all'),
        ],
    )
    def test_resolve(template: str, expected: str):
        """Placeholders are substituted."""
        data, _ = _data(_routes())
        assert data.resolve(template) == expected

    @staticmethod
    def test_resolve_without_placeholders_makes_no_calls():
        """Pure strings and {owner} never hit the network."""
        data, session = _data(_routes())
        assert data.resolve('{owner}') == 'TCI'
        assert session.calls == []

    @staticmethod
    def test_resolve_missing_entity_skips():
        """A placeholder for an absent entity skips."""
        data, _ = _data(_routes(**{'/v3/security/userGroups': EMPTY}))
        with pytest.raises(pytest.skip.Exception, match='user_group'):
            data.resolve('{user_group}')


class TestNoCredentials:
    """Missing credentials."""

    @staticmethod
    def test_no_credentials_skips_every_entity():
        """With no session and no env credentials every entity reports no credentials."""
        data = InstanceData()
        for entity in ('owner', 'user', 'second_user', 'user_group'):
            assert data.outcome(entity) == OUTCOME_NO_CREDENTIALS
        for require in (
            data.require_owner,
            data.require_user,
            data.require_second_user,
            data.require_user_group,
        ):
            with pytest.raises(pytest.skip.Exception, match='no credentials'):
                require()
        assert data.owner_name == 'TCI'

    @staticmethod
    def test_instance_data_fixture_never_raises_without_credentials(
        instance_data: InstanceData,
    ):
        """The session fixture is constructed (no network) even when credentials are absent."""
        assert isinstance(instance_data, InstanceData)
        assert instance_data.owner_name
