"""TcEx Framework Module"""

# third-party
import pytest

# first-party
from tcex.api.tc.v3.tql.tql_operator import TqlOperator
from tests.api.tc.v3.v3_helpers import TestV3, V3Helper
from tests.instance_data import InstanceData


class TestUserGroupSnippets(TestV3):
    """Test TcEx API Interface."""

    v3_helper = V3Helper('user_groups')

    def test_user_group_get_all(self):
        """Test snippet"""
        # Begin Snippet
        for user_group in self.tcex.api.tc.v3.user_groups():
            print(user_group.model.dict(exclude_none=True))
        # End Snippet

    def test_user_group_tql_filter(self):
        """Test snippet"""
        # Begin Snippet
        user_groups = self.tcex.api.tc.v3.user_groups()
        user_groups.filter.name(TqlOperator.EQ, 'temp_user_group')
        for user_group in user_groups:
            print(user_group.model.dict(exclude_none=True))
        # End Snippet

    def test_user_group_get_by_id(self, instance_data: InstanceData):
        """Test snippet"""
        group_id = instance_data.require_user_group().id

        # Begin Snippet
        user_group = self.tcex.api.tc.v3.user_group(id=group_id)
        user_group.get()
        print(user_group.model.dict(exclude_none=True))
        # End Snippet

    @pytest.mark.parametrize(
        argnames='name',
        argvalues=[
            pytest.param('{user_group}', id='user_group'),
        ],
    )
    def test_cached_dict(self, name: str, instance_data: InstanceData):
        """Test that the cached data contains the expected name."""
        name = instance_data.resolve(name)
        # Manual runs of this test case return a runtime of 9 seconds when not cached and
        # less than 0.1 seconds when cached, so the cache is providing a significant performance
        # improvement.

        # clear cache
        # from tcex.pleb.cached_property_filesystem import cached_property_filesystem

        # cached_property_filesystem._reset()

        data = self.tcex.api.tc.v3.user_groups()
        assert name in data.cached_dict, f'User group name {name!r} not found in cache'
