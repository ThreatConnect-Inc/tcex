"""TcEx Framework Module.

Offline tests for the shape of the generated ``cached_dict`` property on the V3 collections that
define one (attribute_types, owners, owner_roles, system_roles, users, user_groups).

``cached_dict`` must return ``{<name or user_name>: <model>.model_dump()}``. The pydantic v1
``.dict()`` and v2 ``.model_dump()`` return equal dicts, so these assertions hold both before and
after the generated code is switched to ``model_dump()``.

These are credential-free unit tests: the collection is built with ``session=None`` and its
``iterate`` method is replaced by stub objects wrapping real models, so nothing touches the network.
The filesystem cache (``cached_property_filesystem``) is redirected into ``tmp_path`` by patching
``tempfile.gettempdir``, so the real ``tcex_cache`` directory is never read or written.
"""

# standard library
import importlib
import tempfile
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

# third-party
import pytest
from deepdiff import DeepDiff

# first-party
from tcex.pleb.cached_property_filesystem import cached_property_filesystem


@pytest.fixture(autouse=True)
def isolated_fs_cache(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    """Redirect the filesystem cache into tmp_path and reset it before the patch is undone.

    Fixture teardown runs in reverse setup order, and this fixture depends on ``monkeypatch``, so
    the ``_reset()`` after the yield runs while ``gettempdir`` still points at ``tmp_path``. This
    prevents ``_reset()`` from deleting real ``tcex_cache/*.pkl`` files.
    """
    monkeypatch.setattr(tempfile, 'gettempdir', lambda: str(tmp_path))
    cached_property_filesystem._reset()  # noqa: SLF001
    yield tmp_path
    cached_property_filesystem._reset()  # noqa: SLF001


def _build(
    module: str, collection_cls: str, model_module: str, model_cls: str, **fields
) -> tuple[object, list[dict]]:
    """Return a fresh collection (iterate stubbed) and the expected model dumps."""
    collection = getattr(importlib.import_module(module), collection_cls)()
    model_type = getattr(importlib.import_module(model_module), model_cls)
    models = [model_type(**fields[key]) for key in sorted(fields)]
    stubs = [SimpleNamespace(model=m) for m in models]
    # fresh instance per test: the in-memory cache lives on the instance
    collection.iterate = lambda *_args, **_kwargs: iter(stubs)  # ty: ignore[invalid-assignment]
    return collection, [m.model_dump() for m in models]


MAX_SIZE = 500


class TestCachedDictShape:
    """Test the ``cached_dict`` property of V3 collections."""

    @staticmethod
    @pytest.mark.parametrize(
        argnames='module,collection_cls,model_module,model_cls,key_field,rows',
        argvalues=[
            pytest.param(
                'tcex.api.tc.v3.attribute_types.attribute_type',
                'AttributeTypes',
                'tcex.api.tc.v3.attribute_types.attribute_type_model',
                'AttributeTypeModel',
                'name',
                [
                    {'name': 'Description', 'max_size': MAX_SIZE},
                    {'name': 'Source', 'max_size': 255},
                ],
                id='attribute-types',
            ),
            pytest.param(
                'tcex.api.tc.v3.security.owners.owner',
                'Owners',
                'tcex.api.tc.v3.security.owners.owner_model',
                'OwnerModel',
                'name',
                [{'name': 'Org One'}, {'name': 'Org Two'}],
                id='owners',
            ),
            pytest.param(
                'tcex.api.tc.v3.security.owner_roles.owner_role',
                'OwnerRoles',
                'tcex.api.tc.v3.security.owner_roles.owner_role_model',
                'OwnerRoleModel',
                'name',
                [{'name': 'Owner Role A'}, {'name': 'Owner Role B'}],
                id='owner-roles',
            ),
            pytest.param(
                'tcex.api.tc.v3.security.system_roles.system_role',
                'SystemRoles',
                'tcex.api.tc.v3.security.system_roles.system_role_model',
                'SystemRoleModel',
                'name',
                [{'name': 'Administrator'}, {'name': 'Api User'}],
                id='system-roles',
            ),
            pytest.param(
                'tcex.api.tc.v3.security.users.user',
                'Users',
                'tcex.api.tc.v3.security.users.user_model',
                'UserModel',
                'user_name',
                [{'user_name': 'alice'}, {'user_name': 'bob'}],
                id='users-keyed-by-user-name',
            ),
            pytest.param(
                'tcex.api.tc.v3.security.user_groups.user_group',
                'UserGroups',
                'tcex.api.tc.v3.security.user_groups.user_group_model',
                'UserGroupModel',
                'name',
                [{'name': 'Group A'}, {'name': 'Group B'}],
                id='user-groups',
            ),
        ],
    )
    def test_cached_dict_values_equal_model_dump(
        isolated_fs_cache: Path,
        module: str,
        collection_cls: str,
        model_module: str,
        model_cls: str,
        key_field: str,
        rows: list[dict],
    ):
        """Assert cached_dict is keyed by the name field and values equal model_dump()."""
        collection, _ = _build(
            module,
            collection_cls,
            model_module,
            model_cls,
            **{str(i): r for i, r in enumerate(rows)},
        )
        model_type = getattr(importlib.import_module(model_module), model_cls)
        expected = {r[key_field]: model_type(**r).model_dump() for r in rows}

        result = collection.cached_dict  # ty: ignore[unresolved-attribute]

        assert set(result) == set(expected)
        ddiff = DeepDiff(expected, result, ignore_order=True)
        assert not ddiff, f'cached_dict shape differs from model_dump(): {ddiff}'
        # snake_case field names, not API aliases
        for value in result.values():
            assert key_field in value

        # any pickle written lives under tmp_path only
        cache_files = list(isolated_fs_cache.rglob('*.pkl'))
        assert cache_files
        for cache_file in cache_files:
            assert cache_file.is_relative_to(isolated_fs_cache)
            assert cache_file.parent.name == 'tcex_cache'

    @staticmethod
    def test_cached_dict_attribute_type_snake_case_keys():
        """Assert attribute type values use snake_case keys (max_size), not the camelCase alias."""
        collection, _ = _build(
            'tcex.api.tc.v3.attribute_types.attribute_type',
            'AttributeTypes',
            'tcex.api.tc.v3.attribute_types.attribute_type_model',
            'AttributeTypeModel',
            a={'name': 'Description', 'max_size': MAX_SIZE},
        )

        result = collection.cached_dict  # ty: ignore[unresolved-attribute]

        assert result['Description']['max_size'] == MAX_SIZE
        assert 'maxSize' not in result['Description']

    @staticmethod
    def test_cached_dict_skips_entries_without_key_field():
        """Assert entries with an empty key field are excluded."""
        collection, _ = _build(
            'tcex.api.tc.v3.security.users.user',
            'Users',
            'tcex.api.tc.v3.security.users.user_model',
            'UserModel',
            a={'user_name': 'alice'},
            b={'user_name': None},
        )

        result = collection.cached_dict  # ty: ignore[unresolved-attribute]

        assert list(result) == ['alice']

    @staticmethod
    def test_cached_dict_cache_written_only_under_tmp_path(
        isolated_fs_cache: Path,
    ):
        """Assert the pickle is written to <tmp_path>/tcex_cache/<Class>_cached_dict.pkl."""
        collection, _ = _build(
            'tcex.api.tc.v3.security.owners.owner',
            'Owners',
            'tcex.api.tc.v3.security.owners.owner_model',
            'OwnerModel',
            a={'name': 'Org One'},
        )

        _ = collection.cached_dict  # ty: ignore[unresolved-attribute]

        assert (isolated_fs_cache / 'tcex_cache' / 'Owners_cached_dict.pkl').is_file()
