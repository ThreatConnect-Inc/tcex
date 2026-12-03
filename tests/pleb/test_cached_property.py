"""Test Module"""  # noqa: INP001

# third-party
import pytest

# first-party
from tcex.pleb.cached_property import cached_property


@pytest.fixture(autouse=True)
def _isolated_instances(monkeypatch):
    """Replace the shared instances list so nothing leaks to other tests in the xdist worker."""
    monkeypatch.setattr(cached_property, 'instances', [])


EXPECTED_VALUE = 42


class Sample:
    """Class with a cached property that counts how often it is computed."""

    def __init__(self):
        """Initialize instance properties."""
        self.calls = 0

    @cached_property
    def value(self) -> int:
        """Return a value and count the call."""
        self.calls += 1
        return EXPECTED_VALUE


class TestCachedProperty:
    """Test Class"""

    @staticmethod
    def test_class_level_read_does_not_record_none():
        """A class-level read must not append None to the instances list."""
        assert isinstance(Sample.value, cached_property)
        assert None not in cached_property.instances

    @staticmethod
    def test_reset_after_class_level_read_does_not_raise():
        """_reset() must not raise after a class-level read."""
        _ = Sample.value
        cached_property._reset()  # noqa: SLF001

    @staticmethod
    def test_instance_level_read_is_cached():
        """Instance-level reads compute once and return the cached value."""
        sample = Sample()
        assert sample.value == EXPECTED_VALUE
        assert sample.value == EXPECTED_VALUE
        assert sample.calls == 1

    @staticmethod
    def test_reset_after_instance_read_does_not_raise():
        """_reset() works for a normally used instance."""
        sample = Sample()
        assert sample.value == EXPECTED_VALUE
        cached_property._reset()  # noqa: SLF001

    @staticmethod
    def test_reset_deletes_cached_property_objects_from_instance_dict():
        """_reset() deletes cached_property objects from __dict__ without RuntimeError."""

        class Holder:
            """Instance whose __dict__ holds cached_property objects."""

        holder = Holder()
        holder.__dict__['first'] = cached_property(lambda _: 1)
        holder.__dict__['keep'] = 'plain'
        holder.__dict__['second'] = cached_property(lambda _: 2)
        cached_property.instances.append(holder)

        cached_property._reset()  # noqa: SLF001

        assert holder.__dict__ == {'keep': 'plain'}
