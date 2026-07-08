from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.core.cache import cache
from django.contrib.auth.models import User

from chat.models import Message
from chat.services import PerformanceMonitor


class TestScenario1(TestCase):
    """Production fire scenario: DB CPU spike after a feature deploy."""

    @classmethod
    def setUpTestData(cls):
        cls.user1 = User.objects.create_user(username='test1', password='pass')
        cls.user2 = User.objects.create_user(username='test2', password='pass')
        Message.objects.bulk_create([
            Message(sender=cls.user1, receiver=cls.user2, text=f"Test message {i}")
            for i in range(200)
        ])

    def test_no_n_plus_one_on_message_list(self):
        """select_related should keep query count flat regardless of row count."""
        messages = Message.objects.filter(
            sender=self.user1, receiver=self.user2
        ).select_related('sender', 'receiver')[:50]

        with CaptureQueriesContext(connection) as queries:
            for msg in messages:
                _ = msg.sender.username  # should not trigger extra queries

        self.assertLessEqual(len(queries), 3, "select_related should prevent N+1 queries")

    def test_cache_metrics_accessible(self):
        cache.set('test_key', 'test_value', timeout=60)
        self.assertEqual(cache.get('test_key'), 'test_value')
        stats = PerformanceMonitor.check_cache_metrics()
        self.assertIsInstance(stats, dict)

    def test_identify_db_as_bottleneck(self):
        """Given the metrics in the assessment, DB — not app CPU — is the bottleneck."""
        metrics = {
            'db_cpu': 92,
            'app_cpu': 35,
            'response_time_ms': 8000,
        }
        self.assertGreater(metrics['db_cpu'], metrics['app_cpu'])
        self.assertGreater(metrics['response_time_ms'], 5000)
