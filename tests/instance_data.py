"""Portable, instance-specific test data (owner, users, user group).

Tests must not hard-code one developer's ThreatConnect instance. This module provides
``InstanceData``, a lazy, per-process (per xdist worker) cache of instance values that are
discovered with a few read-only GETs, or pinned with environment variables.

Environment variables (all optional unless noted):

- ``TC_API_PATH``, ``TC_API_ACCESS_ID``, ``TC_API_SECRET_KEY``: credentials used for discovery
  (the same variables the rest of the suite uses). Without them every entity reports
  ``no credentials`` and the ``require_*`` accessors skip.
- ``TC_TEST_OWNER``: owner name. Falls back to ``TC_OWNER``, then ``'TCI'``. The owner name is
  never discovered; only its id is looked up (``/v2/owners``) by name.
- ``TC_TEST_USER``: pin the primary test user (a ``userName``).
- ``TC_TEST_USER_2``: pin the second test user (a ``userName``); must differ from the first.
- ``TC_TEST_USER_GROUP``: pin the test user group (a group name).

Discovery (when no override is set): users come from ``/v3/security/users`` sorted by id with a
bounded ``resultLimit``; a user must be enabled (``disabled`` is false), must not be an API-only
or service account (derived from ``systemRole``), and must hold a role in the test owner
(``ownerRoles``). The first match is ``user`` and the next distinct match is ``second_user``.
The user group is the first group by id from ``/v3/security/userGroups`` and may be absent.

Overrides go through the same lookup helper as discovery. Single quotes in override values are
escaped for TQL, and an override that matches nothing is recorded as ``absent``.

Per-entity outcomes are ``found``, ``absent``, ``absent (error: 403 forbidden)`` (a key that may
not list users/groups) or ``no credentials``. These skip the test and the reason names the entity,
the outcome, and the environment variable that supplies it. A 401, a 5xx (or any other
unexpected status), or a timeout raises ``InstanceDataError`` from the accessor with the status.

Notification caveat: tests that assign cases or tasks to the discovered user ("first by id") may
notify that real account. Set ``TC_TEST_USER`` (and ``TC_TEST_USER_2``) to designated test users
where that matters.

Credentials are never logged or placed in exception, skip, or assertion messages.
"""

# standard library
import os
import warnings
from dataclasses import dataclass
from typing import Any

# third-party
import pytest
import requests
from requests.packages.urllib3.exceptions import (  # type: ignore[import-untyped]
    InsecureRequestWarning,
)

# first-party
from tcex.input.field_type.sensitive import Sensitive
from tcex.requests_tc.auth.hmac_auth import HmacAuth

# label used for live created data (value-preserving constant)
TEST_LABEL = 'TcEx Testing'

DEFAULT_OWNER = 'TCI'
TIMEOUT = 30
RESULT_LIMIT = 100
API_ROLE_MARKERS = ('api', 'taxii', 'service')

OUTCOME_FOUND = 'found'
OUTCOME_ABSENT = 'absent'
OUTCOME_FORBIDDEN = 'absent (error: 403 forbidden)'
OUTCOME_NO_CREDENTIALS = 'no credentials'

ENV_OWNER = 'TC_TEST_OWNER'
ENV_USER = 'TC_TEST_USER'
ENV_USER_2 = 'TC_TEST_USER_2'
ENV_USER_GROUP = 'TC_TEST_USER_GROUP'

HTTP_OK = 200
HTTP_FORBIDDEN = 403

_USERS_PATH = '/v3/security/users'
_GROUPS_PATH = '/v3/security/userGroups'
_OWNERS_PATH = '/v2/owners'


class InstanceDataError(Exception):
    """Raised when discovery fails in a way that is not a normal permission outcome."""


@dataclass(frozen=True)
class Owner:
    """Test owner (``id`` is None when the owner was not found)."""

    name: str
    id: int | None


@dataclass(frozen=True)
class User:
    """Test user."""

    user_name: str
    id: int
    first_name: str | None = None
    last_name: str | None = None

    def assignee_payload(self) -> dict[str, Any]:
        """Return the assignee payload (``userName`` is the key the API accepts)."""
        return {'type': 'User', 'data': {'userName': self.user_name}}


@dataclass(frozen=True)
class UserGroup:
    """Test user group."""

    name: str
    id: int


@dataclass
class _Entity:
    """Resolved entity value plus its discovery outcome."""

    value: Any
    outcome: str


def tql_escape(value: str) -> str:
    """Escape a value for use inside a single-quoted TQL string."""
    return value.replace('\\', '\\\\').replace("'", "\\'")


def is_api_only(user: dict[str, Any]) -> bool:
    """Return True if the user's systemRole marks an API-only/service account."""
    role = str(user.get('systemRole') or '').lower()
    return any(marker in role for marker in API_ROLE_MARKERS)


def has_owner_role(user: dict[str, Any], owner_name: str) -> bool:
    """Return True if the user holds a role in the owner (``ownerRoles`` is {owner: role})."""
    roles = user.get('ownerRoles')
    if isinstance(roles, dict):
        return owner_name in roles
    if isinstance(roles, list):
        for item in roles:
            name = (
                item.get('ownerName') or item.get('owner') or item.get('name')
                if isinstance(item, dict)
                else item
            )
            if name == owner_name:
                return True
    return False


class InstanceData:
    """Lazy cache of instance-specific test data.

    The constructor never touches the network or raises. Pass ``session`` (and optionally
    ``base_url``) to inject a stub in unit tests.
    """

    def __init__(self, session: Any | None = None, base_url: str | None = None):
        """Initialize instance."""
        self._session = session
        self._base_url = (base_url or os.getenv('TC_API_PATH') or '').rstrip('/')
        self._injected = session is not None
        self._built = False
        self._entities: dict[str, _Entity] = {}
        self._errors: dict[str, InstanceDataError] = {}
        self._candidates: list[dict[str, Any]] | None = None

    # ---- session -------------------------------------------------------------------------

    def _get_session(self) -> Any | None:
        """Return the session, building it lazily; None when credentials are missing."""
        if self._injected:
            return self._session
        if not self._built:
            self._built = True
            base = os.getenv('TC_API_PATH', '').rstrip('/')
            access_id = os.getenv('TC_API_ACCESS_ID', '')
            secret = os.getenv('TC_API_SECRET_KEY', '')
            if base and access_id and secret:
                session = requests.Session()
                session.auth = HmacAuth(access_id, Sensitive(secret))
                session.verify = False  # nosec B501 - dev instance; scoped to this session only
                session.headers.update({'Accept': 'application/json'})
                self._session = session
                self._base_url = base
        return self._session

    def _query(self, label: str, path: str, params: dict[str, Any]) -> Any | None:
        """GET path and return parsed JSON; None means 403 (permission outcome).

        Raises InstanceDataError for 401, 5xx, any other unexpected status, and timeouts/errors.
        """
        session = self._get_session()
        url = f'{self._base_url}{path}'
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', InsecureRequestWarning)
                response = session.get(url, params=params, timeout=TIMEOUT)  # type: ignore[union-attr]
        except requests.RequestException as ex:
            msg = f'{label} discovery failed: GET {path} raised {type(ex).__name__}'
            raise InstanceDataError(msg) from None
        status = response.status_code
        if status == HTTP_FORBIDDEN:
            return None
        if status != HTTP_OK:
            msg = f'{label} discovery failed: GET {path} returned HTTP {status}'
            raise InstanceDataError(msg)
        try:
            return response.json()
        except ValueError:
            msg = f'{label} discovery failed: GET {path} returned a non-JSON body'
            raise InstanceDataError(msg) from None

    def _rows(self, label: str, path: str, params: dict[str, Any]) -> list[dict[str, Any]] | None:
        """Return the ``data`` rows of a v3 list call (None on 403)."""
        body = self._query(label, path, params)
        if body is None:
            return None
        data = body.get('data', []) if isinstance(body, dict) else []
        return data if isinstance(data, list) else []

    def _lookup(self, label: str, path: str, field: str, value: str) -> list[dict[str, Any]] | None:
        """Single lookup helper for overrides: exact name match with escaped TQL."""
        params = {
            'tql': f"{field} EQ '{tql_escape(value)}'",
            'sort': 'id',
            'resultLimit': 1,
        }
        return self._rows(label, path, params)

    def _cached(self, key: str, loader: Any) -> _Entity:
        """Run loader once per key; cache either the entity or the hard error."""
        if key in self._errors:
            raise self._errors[key]
        if key not in self._entities:
            try:
                self._entities[key] = loader()
            except InstanceDataError as ex:
                self._errors[key] = ex
                raise
        return self._entities[key]

    # ---- owner ---------------------------------------------------------------------------

    @property
    def owner_name(self) -> str:
        """Return the owner name: TC_TEST_OWNER > TC_OWNER > 'TCI' (no network)."""
        return os.getenv(ENV_OWNER) or os.getenv('TC_OWNER') or DEFAULT_OWNER

    def _load_owner(self) -> _Entity:
        name = self.owner_name
        if self._get_session() is None:
            return _Entity(Owner(name, None), OUTCOME_NO_CREDENTIALS)
        body = self._query('owner', _OWNERS_PATH, {})
        if body is None:
            return _Entity(Owner(name, None), OUTCOME_FORBIDDEN)
        owners = (body.get('data') or {}).get('owner', []) if isinstance(body, dict) else []
        for o in owners:
            if o.get('name') == name:
                return _Entity(Owner(name, o.get('id')), OUTCOME_FOUND)
        return _Entity(Owner(name, None), OUTCOME_ABSENT)

    @property
    def owner(self) -> Owner:
        """Return the owner (name always set; id looked up by name, None when not found)."""
        return self._cached('owner', self._load_owner).value

    # ---- users ---------------------------------------------------------------------------

    def _candidate_rows(self) -> list[dict[str, Any]] | None:
        """Return enabled, non-API users that hold a role in the owner (None on 403)."""
        rows = self._rows(
            'user',
            _USERS_PATH,
            {'sort': 'id', 'resultLimit': RESULT_LIMIT},
        )
        if rows is None:
            return None
        return [
            r
            for r in rows
            if not r.get('disabled', False)
            and not is_api_only(r)
            and has_owner_role(r, self.owner_name)
        ]

    @staticmethod
    def _to_user(row: dict[str, Any]) -> User:
        return User(
            user_name=row['userName'],
            id=row['id'],
            first_name=row.get('firstName'),
            last_name=row.get('lastName'),
        )

    def _load_users(self) -> None:
        """Resolve user and second_user together (one discovery pass)."""
        no_creds = _Entity(None, OUTCOME_NO_CREDENTIALS)
        if self._get_session() is None:
            self._entities['user'] = no_creds
            self._entities['second_user'] = _Entity(None, OUTCOME_NO_CREDENTIALS)
            return

        try:
            user = self._resolve_user('user', os.getenv(ENV_USER), None)
            second = self._resolve_user('second_user', os.getenv(ENV_USER_2), user.value)
        except InstanceDataError as ex:
            self._errors['user'] = ex
            self._errors['second_user'] = ex
            raise
        self._entities['user'] = user
        self._entities['second_user'] = second

    def _resolve_user(self, key: str, override: str | None, other: User | None) -> _Entity:
        """Resolve one user from an override or from discovery."""
        if override:
            return self._override_user(key, override, other)
        if self._candidates is None:
            candidates = self._candidate_rows()
            if candidates is None:
                return _Entity(None, OUTCOME_FORBIDDEN)
            self._candidates = candidates
        for row in self._candidates:
            if other is None or row['id'] != other.id:
                return _Entity(self._to_user(row), OUTCOME_FOUND)
        return _Entity(None, OUTCOME_ABSENT)

    def _override_user(self, key: str, override: str, other: User | None) -> _Entity:
        """Resolve a user override through the single lookup helper."""
        rows = self._lookup(key, _USERS_PATH, 'userName', override)
        if rows is None:
            return _Entity(None, OUTCOME_FORBIDDEN)
        if not rows:
            return _Entity(None, OUTCOME_ABSENT)
        found = self._to_user(rows[0])
        if other is not None and found.id == other.id:
            return _Entity(None, OUTCOME_ABSENT)
        return _Entity(found, OUTCOME_FOUND)

    def _user_entity(self, key: str) -> _Entity:
        for k in ('user', 'second_user'):
            if k in self._errors:
                raise self._errors[k]
        if key not in self._entities:
            self._load_users()
        return self._entities[key]

    @property
    def user(self) -> User | None:
        """Return the primary test user, or None when absent."""
        return self._user_entity('user').value

    @property
    def second_user(self) -> User | None:
        """Return the second test user (distinct from ``user``), or None when absent."""
        return self._user_entity('second_user').value

    # ---- user group ----------------------------------------------------------------------

    def _load_user_group(self) -> _Entity:
        if self._get_session() is None:
            return _Entity(None, OUTCOME_NO_CREDENTIALS)
        override = os.getenv(ENV_USER_GROUP)
        if override:
            rows = self._lookup('user_group', _GROUPS_PATH, 'name', override)
        else:
            rows = self._rows('user_group', _GROUPS_PATH, {'sort': 'id', 'resultLimit': 1})
        if rows is None:
            return _Entity(None, OUTCOME_FORBIDDEN)
        if not rows:
            return _Entity(None, OUTCOME_ABSENT)
        row = rows[0]
        return _Entity(UserGroup(name=row['name'], id=row['id']), OUTCOME_FOUND)

    @property
    def user_group(self) -> UserGroup | None:
        """Return the test user group, or None when absent."""
        return self._cached('user_group', self._load_user_group).value

    # ---- outcomes and require_* ----------------------------------------------------------

    def outcome(self, entity: str) -> str:
        """Return the discovery outcome for owner/user/second_user/user_group."""
        if entity == 'owner':
            return self._cached('owner', self._load_owner).outcome
        if entity == 'user_group':
            return self._cached('user_group', self._load_user_group).outcome
        return self._user_entity(entity).outcome

    @staticmethod
    def _skip(label: str, outcome: str, env_var: str) -> None:
        pytest.skip(f'{label} unavailable on this instance: {outcome}; set {env_var} to pin one')

    def require_owner(self) -> Owner:
        """Return the owner or skip when its id was not found."""
        owner = self.owner
        if owner.id is None:
            self._skip('owner', self.outcome('owner'), ENV_OWNER)
        return owner

    def require_user(self) -> User:
        """Return the primary user or skip."""
        user = self.user
        if user is None:
            self._skip('user', self.outcome('user'), ENV_USER)
        return user  # type: ignore[return-value]

    def require_second_user(self) -> User:
        """Return the second user or skip."""
        user = self.second_user
        if user is None:
            self._skip('second_user', self.outcome('second_user'), ENV_USER_2)
        return user  # type: ignore[return-value]

    def require_user_group(self) -> UserGroup:
        """Return the user group or skip."""
        group = self.user_group
        if group is None:
            self._skip('user_group', self.outcome('user_group'), ENV_USER_GROUP)
        return group  # type: ignore[return-value]

    # ---- templates -----------------------------------------------------------------------

    def resolve(self, template: str) -> str:
        """Substitute {owner}, {user}, {user_2}, {user_group} (only those present are looked up)."""
        result = template
        if '{owner}' in result:
            result = result.replace('{owner}', self.owner_name)
        if '{user}' in result:
            result = result.replace('{user}', self.require_user().user_name)
        if '{user_2}' in result:
            result = result.replace('{user_2}', self.require_second_user().user_name)
        if '{user_group}' in result:
            result = result.replace('{user_group}', self.require_user_group().name)
        return result
