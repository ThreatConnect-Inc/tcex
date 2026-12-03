"""TcEx Framework Module"""

# third-party
import pytest

# first-party
from tcex import TcEx
from tests.instance_data import InstanceData


class TestGroup1:
    """Test the TcEx Batch Module."""

    def setup_class(self):
        """Configure setup before all tests."""

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-adversary-i1-001', 'Example #1', 'PYTEST1', 'PyTest1'),
            ('pytest-adversary-i1-002', 'Example #2', 'PYTEST2', 'PyTest2'),
            ('pytest-adversary-i1-003', 'Example #3', 'PYTEST3', 'PyTest3'),
            ('pytest-adversary-i1-004', 'Example #4', 'PYTEST4', 'PyTest4'),
        ],
    )
    def test_adversary(
        self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData
    ):
        """Test adversary creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'adversary', name])
        ti = batch.adversary(name=name, xid=xid)
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-campaign-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-campaign-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-campaign-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-campaign-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_campaign(self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData):
        """Test campaign creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'campaign', name])
        ti = batch.campaign(name=name, xid=xid)
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-document-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-document-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-document-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-document-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_document(self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData):
        """Test document creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'document', name])
        ti = batch.document(name=name, file_name='example.txt', xid=xid)
        ti.file_content = 'Example file content'
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-document-malware-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-document-malware-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-document-malware-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-document-malware-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_document_malware(
        self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData
    ):
        """Test document creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'document', name])
        ti = batch.document(name=name, file_name='example.zip', xid=xid)
        ti.malware = True
        ti.password = 'test'
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-email-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-email-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-email-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-email-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_email(self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData):
        """Test email creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'email', name])
        ti = batch.email(
            name=name, subject='subject', header='test', body='this is just a test', xid=xid
        )
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-event-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-event-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-event-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-event-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_event(self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData):
        """Test event creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'event', name])
        ti = batch.event(name=name, event_date='2008-12-12T12:12:12Z', xid=xid)
        # ti = batch.event(name=name, event_date='2008-12-12', xid=xid)
        ti.status = 'Escalated'
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-incident-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-incident-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-incident-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-incident-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_incident(self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData):
        """Test incident creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'incident', name])
        ti = batch.incident(name=name, xid=xid)
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-intrusion_set-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-intrusion_set-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-intrusion_set-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-intrusion_set-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_intrusion_set(
        self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData
    ):
        """Test intrusion_set creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'intrusion_set', name])
        ti = batch.intrusion_set(name=name, xid=xid)
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-report-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-report-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-report-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-report-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_report(self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData):
        """Test report creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'report', name])
        ti = batch.report(name=name, file_name='report.pdf', publish_date='2008-12-12', xid=xid)
        ti.file_content = 'test 123'
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-signature-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-signature-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-signature-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-signature-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_signature(
        self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData
    ):
        """Test signature creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'signature', name])
        ti = batch.signature(
            name=name, file_name='test.snort', file_type='snort', file_text='test', xid=xid
        )
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1

    @pytest.mark.parametrize(
        'name,description,label,tag',
        [
            ('pytest-threat-i1-001', 'Example #1', 'PYTEST:1', 'PyTest1'),
            ('pytest-threat-i1-002', 'Example #2', 'PYTEST:2', 'PyTest2'),
            ('pytest-threat-i1-003', 'Example #3', 'PYTEST:3', 'PyTest3'),
            ('pytest-threat-i1-004', 'Example #4', 'PYTEST:4', 'PyTest4'),
        ],
    )
    def test_threat(self, name, description, label, tag, tcex: TcEx, instance_data: InstanceData):
        """Test threat creation"""
        batch = tcex.api.tc.v2.batch(owner=instance_data.owner_name)
        xid = batch.generate_xid(['pytest', 'threat', name])
        ti = batch.threat(name=name, xid=xid)
        ti.attribute(attr_type='Description', attr_value=description, displayed=True)
        ti.security_label(name=label, description='Pytest Label Description', color='ffc0cb')
        ti.tag(name=tag)
        batch.save(ti)
        batch_status = batch.submit_all()
        batch.close()
        assert batch_status[0].get('status') == 'Completed'
        assert batch_status[0].get('successCount') == 1
