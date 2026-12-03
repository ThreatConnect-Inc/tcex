"""TcEx Framework Module"""
# standard library
# third-party
import pytest

# first-party
from tcex.api.tc.v3.tql.tql_operator import TqlOperator
from tests.api.tc.v3.v3_helpers import TestV3, V3Helper
from tests.instance_data import InstanceData

PERMISSION_MESSAGE = 'System Exclusion List API Access'


def create_or_skip(exclusion_list) -> None:
    """Create the exclusion list; skip only on the 403 account-permission message."""
    try:
        exclusion_list.create()
    except RuntimeError as ex:
        message = str(ex)
        if 'status code: 403' in message and PERMISSION_MESSAGE in message:
            pytest.skip(f'account lacks the {PERMISSION_MESSAGE!r} permission')
        raise


class TestExclusionLists(TestV3):
    """Test TcEx API Interface."""
    v3_helper = V3Helper('exclusion_lists')
    def test_exclusion_list_api_options(self):
        """Test filter keywords."""
        super().obj_api_options()
    def test_exclusion_list_filter_keywords(self):
        """Test filter keywords."""
        super().obj_filter_keywords()
    @pytest.mark.xfail(reason='Verify TC Version running against.')
    def test_exclusion_list_object_properties(self):
        """Test properties."""
        super().obj_properties()
    @pytest.mark.xfail(reason='Verify TC Version running against.')
    def test_exclusion_list_object_properties_extra(self):
        """Test properties."""
        super().obj_properties_extra()
    def test_exclusion_list_get_all(self):
        """Test retrieving all exclusion_lists."""
        exclusion_lists_exists = False
        for _ in self.tcex.api.tc.v3.exclusion_lists():
            exclusion_lists_exists = True
            break
        assert exclusion_lists_exists, 'No exclusion_lists found.'
    def test_exclusion_list_get_by_id(self):
        """Test retrieving a single exclusion_list by id."""
        exclusion_list = self.tcex.api.tc.v3.exclusion_list(id=1)
        exclusion_lists_exists = False
        for exclusion_list in self.tcex.api.tc.v3.exclusion_lists():
            id_ = exclusion_list.model.id
            retrieved_exclusion_list = self.tcex.api.tc.v3.exclusion_list(id=id_)
            retrieved_exclusion_list.get()
            assert retrieved_exclusion_list.model.id == id_
            return
        assert exclusion_lists_exists, 'No exclusion_lists found.'
    def test_exclusion_list_create(self, instance_data: InstanceData):
        """Test creating a new exclusion_list."""
        owner = instance_data.require_owner()
        name = None
        for exclusion_list in self.tcex.api.tc.v3.exclusion_lists():
            name = exclusion_list.model.name
            break
        assert name is not None, 'No exclusion_lists found.'
        details = {
            'name': name,
            'fixedValues': {'mode': 'replace', 'data': [{'value': 'fixedvalue'}]},
            'variableValues': {'mode': 'replace', 'data': [{'value': 'variable*value'}]},
            'owner': owner.name,
            'ownerId': owner.id,
        }
        exclusion_list = self.tcex.api.tc.v3.exclusion_list(**details)
        create_or_skip(exclusion_list)
        try:
            assert exclusion_list.model.id is not None, 'Exclusion List was not created.'
        finally:
            exclusion_list.delete()
    def test_exclusion_list_tql(self, instance_data: InstanceData):
        """Test Artifact get single attached to task by id"""
        # [Create testing] create a temporary exclusion_list
        owner = instance_data.require_owner()
        name = None
        for exclusion_list in self.tcex.api.tc.v3.exclusion_lists():
            name = exclusion_list.model.name
            break
        assert name is not None, 'No exclusion_lists found.'
        details = {
            'name': name,
            'fixedValues': {'mode': 'replace', 'data': [{'value': 'fixedvalue'}]},
            'variableValues': {'mode': 'replace', 'data': [{'value': 'variable*value'}]},
            'owner': owner.name,
            'ownerId': owner.id,
        }
        new_exclusion_list = self.tcex.api.tc.v3.exclusion_list(**details)
        create_or_skip(new_exclusion_list)
        exclusion_lists = self.v3.exclusion_lists()
        exclusion_lists.filter.name(TqlOperator.EQ, name)
        exclusion_lists.filter.id(TqlOperator.EQ, new_exclusion_list.model.id)
        exclusion_lists.filter.owner(TqlOperator.EQ, new_exclusion_list.model.owner_id)
        exclusion_lists.filter.managed(TqlOperator.EQ, False)
        exclusion_lists.filter.active(TqlOperator.EQ, True)
        # [Create Testing] testing setters on model
        try:
            exclusion_list = None
            counter = 0
            for exclusion_list in exclusion_lists:
                counter += 1
            assert counter == 1, 'Exclusion List was not created.'
            assert exclusion_list.model.id == new_exclusion_list.model.id
            assert exclusion_list.model.name == new_exclusion_list.model.name
            assert exclusion_list.model.owner == new_exclusion_list.model.owner
            assert exclusion_list.model.managed is new_exclusion_list.model.managed
            assert exclusion_list.model.active is new_exclusion_list.model.active
        finally:
            new_exclusion_list.delete()
