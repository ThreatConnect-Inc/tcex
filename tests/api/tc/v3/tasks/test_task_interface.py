"""TcEx Framework Module"""

# standard library
import time
from datetime import datetime, timedelta
from random import randint

# third-party
import pytest
from _pytest.fixtures import FixtureRequest

# first-party
from tcex.api.tc.v3.tql.tql_operator import TqlOperator
from tests.api.tc.v3.v3_helpers import TestV3, V3Helper
from tests.instance_data import InstanceData


class TestTasks(TestV3):
    """Test TcEx API Interface."""

    v3_helper = V3Helper('tasks')

    def test_task_api_options(self):
        """Test filter keywords."""
        super().obj_api_options()

    def test_task_filter_keywords(self):
        """Test filter keywords."""
        super().obj_filter_keywords()

    @pytest.mark.xfail(reason='Verify TC Version running against.')
    def test_task_object_properties(self):
        """Test properties."""
        super().obj_properties()

    @pytest.mark.xfail(reason='Verify TC Version running against.')
    def test_task_object_properties_extra(self):
        """Test properties."""
        super().obj_properties_extra()

    def test_task_create_and_retrieve_nested_types(self, request: FixtureRequest):
        """Test Object Creation

        A single test case to hit all sub-type creation (e.g., Notes).
        """
        # [Pre-Requisite] - create case
        case = self.v3_helper.create_case()

        # [Create Testing] define task data
        task_data = {
            'case_id': case.model.id,
            'description': f'a description from {request.node.name}',
            'name': request.node.name,
            'workflow_phase': 0,
            'workflow_step': 1,
            'xid': self.xid(request),
        }

        artifact_data = {
            'intel_type': 'indicator-ASN',
            'summary': f'ASN{randint(100, 999)}',
            'type': 'ASN',
        }

        # [Create Testing] define nested note data
        note_data = {'text': f'sample note for {request.node.name} test case.'}

        # [Create Testing] create the object object
        task = self.v3.task(**task_data)

        # [Create Testing] add the note data to the object
        task.stage_note(note_data)

        # [Create Testing] add the artifact data to the object
        task.stage_artifact(artifact_data)

        # [Create Testing] create the object to the TC API
        task.create()

        # [Retrieve Testing] create the object with id filter,
        # using object id from the object created above
        task = self.v3.task(id=task.model.id)

        # [Retrieve Testing] get the object from the API
        task.get(params={'fields': ['notes', 'artifacts']})

        # [Retrieve Testing] test "notes" method
        notes = self.v3.notes()
        if task.model.id is not None:
            notes.filter.task_id(TqlOperator.EQ, task.model.id)
        else:
            pytest.fail('Task ID is None.')

        assert len(notes) == 1, 'Note was not added/retrieved from task object.'
        for note in task.notes:
            # only a single note was added so text should match
            assert note.model.text == note_data.get('text')

        # [Retrieve Testing] run assertions on the nested note data, which
        # is only available due to params being added to the get() method.
        assert task.model.notes.data is not None, 'No notes were returned.'
        assert task.model.notes.data[0].text == note_data.get('text')

        # [Retrieve Testing] test "artifacts" method
        artifacts = self.v3.artifacts()
        artifacts.filter.task_id(TqlOperator.EQ, task.model.id)
        assert len(artifacts) == 1, 'Task was not added/retrieved from task object.'
        for artifact in task.artifacts:
            # only a single artifact was added so summary should match
            assert artifact.model.summary == artifact_data.get('summary')

        # [Retrieve Testing] run assertions on the nested artifact data, which
        # is only available due to params being added to the get() method.
        assert task.model.artifacts.data is not None, 'No artifacts were returned.'
        assert task.model.artifacts.data[0].summary == artifact_data.get('summary')

        # [Retrieve Testing] run assertions on returned data
        assert task.as_entity == {'type': 'Task', 'id': task.model.id, 'value': task.model.name}
        assert task.model.name == task_data.get('name')
        assert task.model.description == task_data.get('description')
        assert task.model.xid == task_data.get('xid')
        assert task.model.status == 'Open'
        assert task.model.workflow_phase == task_data.get('workflow_phase')
        assert task.model.workflow_step == task_data.get('workflow_step')
        assert task.model.required is False

    def test_task_all_filters(self, request: FixtureRequest):
        """Test TQL Filters for task on a Case"""
        # [Pre-Requisite] - create case
        case = self.v3_helper.create_case()
        if case.model.id is None:
            pytest.fail('Case ID is None.')

        future_1 = datetime.now() + timedelta(days=10)
        future_1 = future_1.strftime('%Y-%m-%dT%H:%M:%S')
        future_2 = datetime.now() + timedelta(days=5)
        future_2 = future_2.strftime('%Y-%m-%dT%H:%M:%S')

        # [Create Testing] define task data
        task_data = {
            'case_id': case.model.id,
            'description': f'a description from {request.node.name}',
            'name': request.node.name,
            'workflow_phase': 0,
            'workflow_step': 1,
            'completed_date': future_1,
            'due_date': future_2,
            'xid': self.xid(request),
        }

        # [Create Testing] define nested note data
        note_data = {'text': f'sample note for {request.node.name} test case.'}
        artifact_data = {
            'intel_type': 'indicator-ASN',
            'summary': f'ASN{randint(100, 999)}',
            'type': 'ASN',
        }

        # [Create Testing] create the object
        task = self.v3.task(**task_data)

        # [Create Testing] add the note data to the object
        task.stage_note(note_data)

        # [Create Testing] add the artifact data to the object
        task.stage_artifact(artifact_data)

        # [Create Testing] create the object to the TC API
        task.create()

        # TODO: Uncomment out once core address update with status code.
        # task.model.status = 'Closed'
        # task.update()

        # [Retrieve Testing] create the object with id filter,
        # using object id from the object created above
        task = self.v3.task(id=task.model.id)

        # [Retrieve Testing] get the object from the API
        task.get(params={'fields': ['notes', 'artifacts']})
        assert task.model.notes.data is not None, 'No notes were returned.'
        note_id = task.model.notes.data[0].id
        assert task.model.artifacts.data is not None, 'No artifacts were returned.'
        artifact_id = task.model.artifacts.data[0].id

        # [Retrieve Testing] retrieve object using tql filters
        tasks = self.v3.tasks()
        if tasks is None:
            pytest.fail('Tasks is None.')

        # [Filter Testing] analytics_score - This works, but
        #     the delay in the score updating takes to long
        # tasks.filter.analytics_score(TqlOperator.GT, 50)

        # [Filter Testing] case_id
        tasks.filter.case_id(TqlOperator.EQ, case.model.id)
        if task.model.completed_date:
            tasks.filter.completed_date(TqlOperator.EQ, task.model.completed_date)
        tasks.filter.due_date(TqlOperator.EQ, task_data['due_date'])
        if task.model.id is not None:
            tasks.filter.id(TqlOperator.EQ, task.model.id)
        tasks.filter.description(TqlOperator.EQ, task_data['description'])
        if task.model.status is not None:
            tasks.filter.status(TqlOperator.EQ, task.model.status)
        tasks.filter.workflow_phase(TqlOperator.EQ, task_data['workflow_phase'])
        tasks.filter.workflow_step(TqlOperator.EQ, task_data['workflow_step'])
        tasks.filter.xid(TqlOperator.EQ, task_data['xid'])
        tasks.filter.required(TqlOperator.EQ, False)
        tasks.filter.name(TqlOperator.EQ, task_data['name'])
        tasks.filter.has_case.id(TqlOperator.EQ, case.model.id)
        if artifact_id is not None:
            tasks.filter.has_artifact.id(TqlOperator.EQ, artifact_id)
        if note_id is not None:
            tasks.filter.has_note.id(TqlOperator.EQ, note_id)
        # TODO: [PLAT-????] Outstanding core bug relating to this filter
        # tasks.filter.case_severity(TqlOperator.EQ, case.model.severity)
        # tasks.filter.completed_by(TqlOperator.NE, None)

        for task in tasks:
            assert task.model.name == task_data.get('name')
            break
        else:
            assert False, f'No task found for tql -> {tasks.tql.as_str}'

    def test_task_get_by_tql_filter_fail_tql(self):
        """Test Task Get by TQL"""
        # retrieve object using TQL
        tasks = self.v3.tasks()
        tasks.filter.tql = 'Invalid TQL'

        # [Fail Testing] validate the object is removed
        with pytest.raises(RuntimeError) as exc_info:
            for _ in tasks:
                pass

        # [Fail Testing] assert error message contains the correct code
        # error -> "(950, 'Error during pagination. API status code: 400, ..."
        assert '950' in str(exc_info.value)
        assert tasks.request.status_code == 400

    def test_task_create_by_case_xid(self, request: FixtureRequest):
        """Test Task Creation"""
        # [Pre-Requisite] - create case and provide a unique xid
        case_xid = self.xid(request)
        case = self.v3_helper.create_case(xid=case_xid)

        # [Create Testing] define object data
        task_data = {
            'case_xid': case.model.xid,
            'description': f'a description from {request.node.name}',
            'name': request.node.name,
            'workflow_phase': 0,
            'workflow_step': 1,
            'xid': self.xid(request),
        }

        # [Create Testing] create the object
        task = self.v3.task(**task_data)

        # [Create Testing] create the object to the TC API
        task.create()

        # [Retrieve Testing] create the object with id filter,
        # using object id from the object created above
        task = self.v3.task(id=task.model.id)

        # [Retrieve Testing] get the object from the API
        task.get()

        # [Retrieve Testing] run assertions on returned data
        assert task.as_entity == {'type': 'Task', 'id': task.model.id, 'value': task.model.name}
        assert task.model.name == task_data.get('name')
        assert task.model.description == task_data.get('description')
        assert task.model.xid == task_data.get('xid')
        assert task.model.status == 'Open'
        assert task.model.workflow_phase == task_data.get('workflow_phase')
        assert task.model.workflow_step == task_data.get('workflow_step')
        assert task.model.required is False

    def test_task_delete_by_id(self, request: FixtureRequest):
        """Test Task Deletion"""
        # [Pre-Requisite] - create case and provide a unique xid
        case = self.v3_helper.create_case()

        # [Create Testing] define task data
        task_data = {
            'case_id': case.model.id,
            'description': f'a description from {request.node.name}',
            'name': request.node.name,
            'workflow_phase': 0,
            'workflow_step': 1,
            'xid': self.xid(request),
        }

        # [Create Testing] create the object
        task = self.v3.task(**task_data)

        # [Create Testing] create the object to the TC API
        task.create()

        # [Retrieve Testing] create the object with id filter,
        # using object id from the object created above
        task = self.v3.task(id=task.model.id)

        # [Delete Testing] remove the object
        task.delete()

        # [Delete Testing] validate the object is removed
        with pytest.raises(RuntimeError) as exc_info:
            task.get()

        # [Delete Testing] assert error message contains the correct code
        # error -> "(952, 'Error during GET. API status code: 404, ..."
        assert '952' in str(exc_info.value)

    def test_task_get_many(self, request: FixtureRequest):
        """Test Task Get Many"""
        # [Pre-Requisite] - create case
        case = self.v3_helper.create_case()
        if case.model.id is None:
            pytest.fail('Case ID is None')

        task_count = 10
        task_ids = []
        for _ in range(0, task_count):
            # [Create Testing] define task data
            task_data = {
                'case_id': case.model.id,
                'description': 'a description from pytest test',
                'name': f'{request.node.name}-{randint(100, 999)}',
            }

            # [Create Testing] create the object
            task = self.v3.task(**task_data)

            # [Create Testing] create the object to the TC API
            task.create()
            task_ids.append(task.model.id)

        # [Retrieve Testing] iterate over all object looking for needle
        tasks = self.v3.tasks(params={'resultLimit': 5})
        tasks.filter.case_id(TqlOperator.EQ, case.model.id)
        for task in tasks:
            assert task.model.id in task_ids
            task_ids.remove(task.model.id)

        assert len(tasks) == task_count
        assert not task_ids, 'Not all tasks were returned.'

    def test_task_get_single_by_id_properties(
        self, request: FixtureRequest, instance_data: InstanceData
    ):
        """Test Task get single attached to task by id"""
        # [Pre-Requisite] - create case
        case = self.v3_helper.create_case()

        # [Pre-Requisite] - create a task which the main task is dependent on
        task_data = {
            'case_id': case.model.id,
            'description': f'a description for {request.node.name}',
            'name': request.node.name,
            'workflow_phase': 0,
            'workflow_step': 1,
        }
        task_2 = self.v3.task(**task_data)
        task_2.create()

        # [Pre-Requisite] - construct some timestamps in the future for completed and due by fields.
        future_1 = datetime.now() + timedelta(days=10)
        future_2 = datetime.now() + timedelta(days=5)

        # [Pre-Requisite] construct the artifacts model
        artifact_count = 10
        artifact_summaries = []
        artifact_data = {'data': []}
        for _ in range(0, artifact_count):
            # [Pre-Requisite] define artifact data
            summary = f'ASN{randint(100, 999)}'
            artifact_data['data'].append(
                {
                    'intel_type': 'indicator-ASN',
                    'summary': summary,
                    'type': 'ASN',
                    'note_text': 'artifact note text',
                }
            )
            artifact_summaries.append(summary)

        # [Pre-Requisite] construct the notes model
        note_count = 10
        notes_text = []
        note_data = {'data': []}
        for _ in range(0, note_count):
            # [Pre-Requisite] define note data
            text = f'sample note generated: {time.time()} for {request.node.name} test task.'
            note_data['data'].append({'text': text})

            notes_text.append(text)

        assignee = instance_data.require_user().assignee_payload()
        # [Create Testing] define task data
        task_data = {
            'case_id': case.model.id,
            'artifacts': artifact_data,
            'assignee': assignee,
            'completed_date': future_2,
            'dependent_on_id': task_2.model.id,
            'description': f'a description from {request.node.name}',
            'due_date': future_1,
            'name': request.node.name,
            'notes': note_data,
            'status': 'Pending',  # It is always pending because of the depended on task
            'required': False,
            'workflow_phase': 0,
        }

        # [Create Testing] add the note data to the object
        task = self.v3.task()

        # [Create Testing] testing setters on model
        task.model.artifacts = task_data['artifacts']
        task.model.assignee = task_data['assignee']
        task.model.case_id = task_data['case_id']
        task.model.dependent_on_id = task_data['dependent_on_id']
        task.model.description = task_data['description']
        task.model.due_date = task_data['due_date']
        task.model.completed_date = task_data['completed_date']
        task.model.name = task_data['name']
        task.model.notes = task_data['notes']
        task.model.required = task_data['required']
        task.model.status = task_data['status']
        task.model.workflow_phase = task_data['workflow_phase']

        # [Create Testing] create the object to the TC API
        task.create()

        # [Retrieve Testing] create the object with id filter,
        # using object id from the object created above
        task = self.v3.task(id=task.model.id)

        # [Retrieve Testing] get the object from the API
        task.get(params={'fields': ['_all_']})

        # [Retrieve Testing] run assertions on returned data
        assert task.model.case_id == case.model.id
        assert task.model.name == task_data['name']
        assert task.model.required == task_data['required']
        assert task.model.status == task_data['status']
        assert task.model.workflow_phase == task_data['workflow_phase']
        assert task.model.assignee.type == assignee['type']
        # TODO: revisit this assertion
        # assert task.model.assignee.data.user_name == assignee['data']['userName']
        assert task.model.notes.data is not None, 'Notes should not be None'
        for note in task.model.notes.data:
            assert note.text in notes_text
            notes_text.remove(note.text)
        assert not notes_text, 'Incorrect amount of notes were retrieved'
        assert task.model.artifacts.data is not None, 'Artifacts should not be None'
        for artifact in task.model.artifacts.data:
            assert artifact.summary in artifact_summaries
            artifact_summaries.remove(artifact.summary)
        assert not artifact_summaries, 'Incorrect amount of artifacts were retrieved'

    def test_task_update_properties(self, request: FixtureRequest, instance_data: InstanceData):
        """Test updating artifacts properties"""
        # [Pre-Requisite] - create case
        case = self.v3_helper.create_case()

        # [Pre-Requisite] define assignee data
        assignee = instance_data.require_user().assignee_payload()

        # [Pre-Requisite] - create a task which the main task is dependent on
        task_data = {
            'assignee': assignee,
            'case_id': case.model.id,
            'description': f'a description for {request.node.name}',
            'name': f'dependent on {request.node.name}',
        }
        task = self.v3.task(**task_data)
        task.create()

        # This was tested locally since no Groups are on the system by default
        assignee = {'type': 'Group', 'data': {'name': 'temp_user_group'}}

        # [Update Testing] update object properties
        task_data = {
            # 'assignee': assignee,
            'description': f'a description from {request.node.name}',
            'name': request.node.name,
        }

        # task.model.assignee = assignee
        task.model.description = task_data.get('description')
        task.model.name = task_data.get('name')

        # [Update Testing] update the object to the TC API
        task.update()

        # [Retrieve Testing] get the object from the API
        task.get(params={'fields': ['_all_']})

        # [Retrieve Testing] run assertions on returned data
        # assert task.model.assignee.type == assignee.get('type')
        # assert task.model.assignee.data.user_name == assignee.get('data').get('userName')
        assert task.model.description == task_data.get('description')
        assert task.model.name == task_data.get('name')
