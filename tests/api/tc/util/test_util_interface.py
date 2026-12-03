"""TestUtilInterface for TcEx API TC Util Interface Module Testing.

This module contains comprehensive test cases for the TcEx API TC Util Interface Module,
specifically testing utility interface functionality including variable resolution,
API integration, and proper configuration behavior across different input formats
and validation scenarios for ThreatConnect utility operations.

Classes:
    TestUtilInterface: Test class for TcEx API TC Util Interface Module functionality

TcEx Module Tested: api.tc.util
"""

from typing import ClassVar

import pytest


from tcex.api.tc.v3.v3 import V3
from tcex.tcex import TcEx
from tests.api.tc.v3.v3_helpers import TestV3, V3Helper


class TestUtilInterface(TestV3):
    """TestUtilInterface for TcEx API TC Util Interface Module Testing.

    This class provides comprehensive testing for the TcEx API TC Util Interface Module,
    covering various utility interface scenarios including variable resolution,
    API integration, and proper configuration behavior for ThreatConnect
    utility operations and interface testing.
    """

    tcex: TcEx
    v3: V3
    v3_helper = V3Helper('artifact_types')

    def setup_method(self) -> None:
        """Configure setup before all tests.

        This method is called before each test method to initialize
        the TcEx instance and V3 API helper for utility interface testing.
        """
        # Setup method for initializing test environment
        self.tcex = self.v3_helper.tcex
        self.v3 = self.v3_helper.v3

    # Maps each resolvable variable to the endpoint and field holding its values. Kept separate
    # from ThreatIntelUtil.resolvable_variables so the test acts as an independent oracle.
    _variable_sources: ClassVar[dict[str, tuple[str, str]]] = {
        '${API_USERS}': ('/v3/security/users', 'userName'),
        '${ARTIFACT_TYPES}': ('/v3/artifactTypes', 'name'),
        '${ATTRIBUTES}': ('/v3/attributeTypes', 'name'),
        '${OWNERS}': ('/v3/security/owners', 'name'),
        '${USER_GROUPS}': ('/v3/security/userGroups', 'name'),
        '${USERS}': ('/v3/security/users', 'userName'),
        '${WORKFLOW_TEMPLATES}': ('/v3/workflowTemplates?tql=active = true', 'name'),
    }

    def _instance_values(self, variable: str) -> list[str]:
        """Return the values a variable should resolve to, read directly from the instance.

        This intentionally does not call resolve_variables so it can act as an oracle.

        Args:
            variable: The resolvable variable (e.g., ${OWNERS}).

        Returns:
            The expected values for the variable on the current instance.
        """
        if variable == '${GROUP_TYPES}':
            return list(self.v3.ti.ti_utils.group_types)

        if variable == '${INDICATOR_TYPES}':
            r = self.tcex.session.tc.get('/v2/types/indicatorTypes')
            assert r.ok, f'Could not retrieve indicator types: {r.status_code}'
            return [str(i['name']) for i in r.json().get('data', {}).get('indicatorType', [])]

        url, field = self._variable_sources[variable]
        r = self.tcex.session.tc.get(url, params={'resultLimit': 10_000})
        assert r.ok, f'Could not retrieve {variable}: {r.status_code}'
        return [str(i[field]) for i in r.json().get('data', []) if field in i]

    # User groups and workflow templates are not auto staged on new instances, so expected values
    # are derived from the instance at runtime instead of being hardcoded.
    @pytest.mark.parametrize(
        argnames='variables,omit_empty',
        argvalues=[
            pytest.param(
                # every variable in one call; variables without data on the instance are omitted
                [
                    '${API_USERS}',
                    '${ARTIFACT_TYPES}',
                    '${ATTRIBUTES}',
                    '${GROUP_TYPES}',
                    '${INDICATOR_TYPES}',
                    '${OWNERS}',
                    '${USER_GROUPS}',
                    '${USERS}',
                    '${WORKFLOW_TEMPLATES}',
                ],
                True,
                id='pass-all-variables-and-passthrough',
            ),
            pytest.param(['${API_USERS}', '${OWNERS}'], False, id='pass-api-users-owners'),
            pytest.param(['${USERS}', '${OWNERS}'], False, id='pass-users-owners'),
        ],
    )
    def test_resolve_variables_instance_data(self, variables: list[str], omit_empty: bool):
        """Test Resolve Variables against values derived from the current instance.

        Args:
            variables: The variables to resolve.
            omit_empty: Omit variables with no data (True) or skip the test (False).
        """
        passthrough = 'Unique input'
        expected: set[str] = {passthrough} if omit_empty else set()
        input_value: list[str] = []
        omitted: list[str] = []
        for variable in variables:
            values = self._instance_values(variable)
            if not values:
                if not omit_empty:
                    pytest.skip(f'No data for {variable} on this instance.')
                omitted.append(variable)
                continue
            input_value.append(variable)
            expected.update(values)

        if omitted:
            print(f'Omitted variables with no data on this instance: {omitted}')  # noqa: T201

        if not input_value:
            pytest.skip('No variables have data on this instance.')

        if omit_empty:
            input_value.append(passthrough)

        resolved_variables = self.v3.ti.ti_utils.resolve_variables(input_value)
        assert expected <= set(resolved_variables)

    @pytest.mark.parametrize(
        'input_value,expected_value,fail_test',
        [
            (['${INDICATOR_TYPES} '], ['EmailAddress', 'Host', 'Registry Key'], False),
            (
                ['${INDICATOR_TYPES} '],
                ['EmailAddress', 'Host', 'Registry Key', 'Invalid subset item'],
                True,
            ),
        ],
    )
    def test_resolve_variables(
        self, input_value: list, expected_value: list, fail_test: bool
    ) -> None:
        """Test Resolve Variables for TcEx API TC Util Interface Module.

        This test case verifies that the utility interface correctly resolves
        various variable types including API users, artifact types, attributes,
        group types, indicator types, owners, user groups, users, and workflow
        templates, ensuring proper variable substitution and validation.

        Parameters:
            input_value: The list of input variables to resolve
            expected_value: The expected resolved values for validation
            fail_test: Boolean flag indicating if this test should fail

        This test validates the variable resolution capabilities and
        API integration functionality of the utility interface.
        """
        resolved_variables = self.v3.ti.ti_utils.resolve_variables(input_value)

        if fail_test is False:
            assert set(expected_value) <= set(resolved_variables), (
                f'expected values ({expected_value}) are not subset of resolved variables '
                f'({resolved_variables})'
            )
        else:
            assert not set(expected_value) <= set(resolved_variables), (
                f'expected values ({expected_value}) should not be subset of resolved variables '
                f'({resolved_variables}) for fail test'
            )
