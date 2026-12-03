"""TcEx Framework Module.

Offline tests for the code emitted by ``GenerateObjectABC._gen_code_container_cached_dict_property``
in the V3 code generator.

The generated ``cached_dict`` must use the pydantic v2 ``model_dump()`` API (not the removed v1
``.dict()``) and must be syntactically valid Python.

``GenerateABC.__init__`` only stores the type, reads the ``TC_API_PATH`` env var and builds
``Util()``; it performs no schema fetch and no filesystem access, so a real generator subclass is
instantiated here. These are credential-free unit tests and never hit the network.
"""

# standard library
import ast

# third-party
import pytest

# first-party
from tcex.api.tc.v3._gen._gen_object_abc import GenerateObjectABC
from tcex.util.string_operation import SnakeString


class _Generator(GenerateObjectABC):
    """Concrete subclass of the abstract generator base for testing."""


class TestGenObjectAbcCachedDict:
    """Test the generated cached_dict property code."""

    @staticmethod
    @pytest.mark.parametrize(
        argnames='type_,key_field',
        argvalues=[
            pytest.param('users', 'user_name', id='users-keyed-by-user-name'),
            pytest.param('owners', 'name', id='owners-keyed-by-name'),
            pytest.param('attribute_types', 'name', id='attribute-types-keyed-by-name'),
        ],
    )
    def test_cached_dict_emits_model_dump(type_: str, key_field: str):
        """Assert the emitted code uses model_dump() and not the v1 dict() API."""
        generator = _Generator(SnakeString(type_))

        code = generator._gen_code_container_cached_dict_property()  # noqa: SLF001

        assert f'at.model.{key_field}: at.model.model_dump()' in code
        assert f'if at.model.{key_field}' in code
        assert '.model_dump()' in code
        assert '.dict(' not in code

    @staticmethod
    @pytest.mark.parametrize(
        argnames='type_',
        argvalues=[
            pytest.param('users', id='users'),
            pytest.param('owners', id='owners'),
        ],
    )
    def test_cached_dict_code_is_valid_python(type_: str):
        """Assert the emitted method parses when wrapped in a minimal class body."""
        generator = _Generator(SnakeString(type_))

        code = generator._gen_code_container_cached_dict_property()  # noqa: SLF001
        source = f'class Collection:\n{code}\n'

        tree = ast.parse(source)  # raises SyntaxError on invalid output
        methods = [n.name for n in tree.body[0].body if isinstance(n, ast.FunctionDef)]
        assert methods == ['cached_dict']

    @staticmethod
    def test_cached_dict_registers_cache_import():
        """Assert the filesystem-cache import requirement is registered."""
        generator = _Generator(SnakeString('users'))

        generator._gen_code_container_cached_dict_property()  # noqa: SLF001

        assert (
            'from tcex.pleb.cached_property_filesystem import cached_property_filesystem'
            in generator.requirements['first-party']
        )

    @staticmethod
    def test_cached_dict_not_emitted_for_other_types():
        """Assert types without a cached_dict return an empty string."""
        generator = _Generator(SnakeString('cases'))

        assert generator._gen_code_container_cached_dict_property() == ''  # noqa: SLF001
