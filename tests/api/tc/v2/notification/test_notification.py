"""TcEx Framework Module"""

# standard library
import os

# third-party
import pytest

# first-party
from tcex.tcex import TcEx
from tests.instance_data import ENV_USER, InstanceData


class TestNotification:
    """Test the TcEx Notification Module."""

    @staticmethod
    def test_notification_organization(tcex: TcEx):
        """Test Org notification."""
        notification = tcex.api.tc.v2.notification
        notification.org(notification_type='PyTest notification', priority='Low')
        status = notification.send(message='High alert send to organization.')
        assert status.get('status') == 'Success'

    @staticmethod
    def test_notification_recipients(tcex: TcEx, instance_data: InstanceData):
        """Test recipient notification.

        This sends a real notification to the recipient, so TC_TEST_USER must be set explicitly
        to a designated test user (discovery of "first user by id" could notify a real account).
        """
        if not os.getenv(ENV_USER):
            pytest.skip(f'sends a real notification; set {ENV_USER} to a designated test user')
        notification = tcex.api.tc.v2.notification
        notification.recipients(
            notification_type='PyTest recipients notification',
            recipients=instance_data.require_user().user_name,
            priority='High',
        )
        status = notification.send(message='High alert send to recipients.')
        assert status.get('status') == 'Success'

    @staticmethod
    def test_notification_invalid_recipients(tcex: TcEx):
        """Test invalid recipient notification."""
        notification = tcex.api.tc.v2.notification
        notification.recipients(
            notification_type='PyTest recipients notification',
            recipients='bob@tci.ninja',
            priority='High',
        )
        status = notification.send(message='High alert send to recipients.')
        assert status.get('status') == 'Failure'
