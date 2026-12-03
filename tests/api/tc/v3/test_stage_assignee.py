"""Offline unit tests for stage_assignee on Case and Task (no network)."""

# third-party
import pytest

# first-party
from tcex.api.tc.v3.cases.case import Case
from tcex.api.tc.v3.security.assignee_model import AssigneeModel
from tcex.api.tc.v3.security.assignee_user_group_model import AssigneeUserGroupModel
from tcex.api.tc.v3.security.assignee_user_model import AssigneeUserModel
from tcex.api.tc.v3.security.user_groups.user_group_model import UserGroupModel
from tcex.api.tc.v3.security.users.user_model import UserModel
from tcex.api.tc.v3.tasks.task import Task

GROUP_ID = 10
USER_ID = 20
DICT_ID = 5
ORIG_GROUP_ID = 2


def _user_assignee() -> AssigneeModel:
    """Return an assignee currently set to a User."""
    return AssigneeModel(type='User', data=AssigneeUserModel(id=1, user_name='orig'))


def _group_assignee() -> AssigneeModel:
    """Return an assignee currently set to a Group."""
    return AssigneeModel(type='Group', data=AssigneeUserGroupModel(id=2, name='orig'))


def _build(cls, assignee: AssigneeModel):
    """Return a Case/Task with the given assignee and no session."""
    obj = cls()
    obj.model.assignee = assignee
    return obj


@pytest.mark.parametrize('cls', [Case, Task], ids=['case', 'task'])
class TestStageAssignee:
    """Test stage_assignee for both Case and Task."""

    @pytest.mark.parametrize(
        argnames='type_,data_factory',
        argvalues=[
            pytest.param('Group', lambda: UserGroupModel(id=10), id='group-usergroupmodel'),
            pytest.param(
                'Group', lambda: AssigneeUserGroupModel(id=10), id='group-assigneeusergroupmodel'
            ),
            pytest.param('group', lambda: UserGroupModel(id=10), id='group-lowercase'),
        ],
    )
    def test_group_data_on_user_assignee(self, cls, type_, data_factory):
        """Staging a group model flips the assignee type from User to Group."""
        obj = _build(cls, _user_assignee())
        obj.stage_assignee(type_, data_factory())

        assert obj.model.assignee.type == 'Group'
        assert obj.model.assignee.data.id == GROUP_ID
        assert obj.model.assignee.data._staged is True  # noqa: SLF001

    @pytest.mark.parametrize(
        argnames='type_,data_factory',
        argvalues=[
            pytest.param('User', lambda: UserModel(id=20, user_name='u'), id='user-usermodel'),
            pytest.param(
                'User', lambda: AssigneeUserModel(id=20, user_name='u'), id='user-assigneeusermodel'
            ),
            pytest.param('user', lambda: UserModel(id=20, user_name='u'), id='user-lowercase'),
        ],
    )
    def test_user_data_on_group_assignee(self, cls, type_, data_factory):
        """Staging a user model flips the assignee type from Group to User."""
        obj = _build(cls, _group_assignee())
        obj.stage_assignee(type_, data_factory())

        assert obj.model.assignee.type == 'User'
        assert obj.model.assignee.data.id == USER_ID
        assert obj.model.assignee.data._staged is True  # noqa: SLF001

    def test_unrecognized_type_leaves_type_unchanged(self, cls):
        """An unrecognized type string does not alter assignee.type."""
        obj = _build(cls, _user_assignee())
        obj.stage_assignee('bogus', UserGroupModel(id=10))

        assert obj.model.assignee.type == 'User'
        assert obj.model.assignee.data.id == GROUP_ID

    @pytest.mark.parametrize(
        argnames='type_,expected',
        argvalues=[
            pytest.param('User', 'User', id='user'),
            pytest.param('group', 'Group', id='group-lowercase'),
        ],
    )
    def test_dict_branch(self, cls, type_, expected):
        """A dict is wrapped in an AssigneeModel of the matching type."""
        obj = _build(cls, AssigneeModel())
        obj.stage_assignee(type_, {'id': 5})

        assert obj.model.assignee.type == expected
        assert obj.model.assignee.data.id == DICT_ID
        assert obj.model.assignee.data._staged is True  # noqa: SLF001

    def test_assignee_model_branch(self, cls):
        """An AssigneeModel replaces the assignee wholesale."""
        obj = _build(cls, _user_assignee())
        obj.stage_assignee('Group', _group_assignee())

        assert obj.model.assignee.type == 'Group'
        assert obj.model.assignee.data.id == ORIG_GROUP_ID
        assert obj.model.assignee.data._staged is True  # noqa: SLF001

    def test_invalid_data_raises(self, cls):
        """Unsupported data raises RuntimeError."""
        obj = _build(cls, _user_assignee())
        with pytest.raises(RuntimeError, match='Invalid type'):
            obj.stage_assignee('User', 'not-a-model')  # type: ignore
