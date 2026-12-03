"""TcEx Framework Module"""

# third-party
import pytest

# first-party
from tcex.api.tc.v3.tql.tql_operator import TqlOperator
from tests.api.tc.v3.v3_helpers import TestV3, V3Helper
from tests.instance_data import InstanceData


class TestUserSnippets(TestV3):
    """Test TcEx API Interface."""

    v3_helper = V3Helper('users')

    def test_user_get_all(self):
        """Test snippet"""
        # Begin Snippet
        for user in self.tcex.api.tc.v3.users():
            print(user.model.dict(exclude_none=True))
        # End Snippet

    def test_user_tql_filter(self, instance_data: InstanceData):
        """Test snippet"""
        test_user = instance_data.require_user()
        first_name = test_user.first_name
        last_name = test_user.last_name
        user_name = test_user.user_name
        if not first_name or not last_name:
            pytest.skip('instance user has no first/last name to filter on')

        # Begin Snippet
        users = self.tcex.api.tc.v3.users()
        users.filter.first_name(TqlOperator.EQ, first_name)
        users.filter.last_name(TqlOperator.EQ, last_name)
        users.filter.user_name(TqlOperator.EQ, user_name)
        for user in users:
            print(user.model.dict(exclude_none=True))
        # End Snippet

    def test_user_get_by_id(self, instance_data: InstanceData):
        """Test snippet"""
        user_name = instance_data.require_user().user_name

        # Begin Snippet
        users = self.tcex.api.tc.v3.users()
        users.filter.user_name(TqlOperator.EQ, user_name)
        user_id = None
        for user in users:
            print(user.model.dict(exclude_none=True))
            user_id = user.model.id
        # End Snippet

        if user_id is None:
            pytest.fail(f'User {user_name} not found')

        user = self.tcex.api.tc.v3.user(id=user_id)
        user.get()
        assert user.model.id == user_id
        assert user.model.user_name == user_name

    @pytest.mark.parametrize(
        argnames='name',
        argvalues=[
            pytest.param('{user}', id='instance_user'),
        ],
    )
    def test_cached_dict(self, name: str, instance_data: InstanceData):
        """Test that the cached data contains the expected name."""
        name = instance_data.resolve(name)
        # Manual runs of this test case return a runtime of 9 seconds when not cached and
        # less than 0.1 seconds when cached, so the cache is providing a significant performance
        # improvement.
        data = self.tcex.api.tc.v3.users()
        assert name in data.cached_dict, f'User name {name!r} not found in cache'
