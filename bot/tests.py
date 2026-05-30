from datetime import datetime

from django.test import TestCase
from django.utils import timezone

from .models import deserialize_face_print, serialize_face_print, StudentProfile
from .utils import calculate_active_school_sessions, format_session_status


class LibraryBotUtilityTest(TestCase):
    def test_face_print_serialize_deserialize(self):
        face_vector = [0.03] * 128
        payload = serialize_face_print(face_vector)
        decoded = deserialize_face_print(payload)

        self.assertEqual(decoded.shape, (128,))
        self.assertAlmostEqual(decoded[0], 0.03, places=5)
        self.assertEqual(decoded.tolist(), [0.03] * 128)

    def test_school_session_is_active(self):
        test_time = timezone.make_aware(datetime(2026, 5, 25, 10, 0))
        active = calculate_active_school_sessions(test_time)
        self.assertIn('9-A', active)
        self.assertIn('10-A', active)

    def test_session_status_message_when_active(self):
        test_time = timezone.make_aware(datetime(2026, 5, 26, 10, 0))
        message = format_session_status(test_time)
        self.assertIn('Active session(s):', message)

    def test_student_profile_session_label(self):
        profile = StudentProfile(
            student_id='S123',
            first_name='Jane',
            last_name='Doe',
            grade=11,
            section='B',
            academic_session='11-B',
        )
        self.assertEqual(profile.session_label, '11-B')
        self.assertEqual(str(profile), 'Jane Doe [S123]')
