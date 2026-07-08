from unittest.mock import patch
from django.test import TransactionTestCase
from django.core.cache import cache
from django.contrib.auth.models import User
from django.db import connection
from django.utils import timezone

from chat.cache_utils import chat_cache_key
from chat.services import MessageService
from chat.models import Message


class TestScenario2(TransactionTestCase):
    """
    Regression tests for the hidden bug in the original send_message snippet:
    asymmetric cache keys, missing atomicity, and unhandled cache/task failures.
    """

    def setUp(self):
        self.user1 = User.objects.create_user(username='sender', password='pass')
        self.user2 = User.objects.create_user(username='receiver', password='pass')
        cache.clear()

    def test_cache_key_is_order_independent(self):
        """This is the exact bug reported: 'latest message sometimes missing'."""
        key_forward = chat_cache_key(self.user1.id, self.user2.id)
        key_reverse = chat_cache_key(self.user2.id, self.user1.id)
        self.assertEqual(key_forward, key_reverse)
        self.assertEqual(key_forward, f"chat_{min(self.user1.id, self.user2.id)}_{max(self.user1.id, self.user2.id)}")

    def test_message_persists_even_if_cache_fails(self):
        """Test that message is saved even when cache fails."""
        with patch('chat.services.cache.set', side_effect=Exception("Cache down")):
            message = MessageService.send_message(self.user1, self.user2, "Test message")

            # Message must exist regardless of cache failure.
            self.assertTrue(Message.objects.filter(id=message.id).exists())
            self.assertEqual(message.text, "Test message")

            # Cache doesn't have the key since it failed.
            cache_key = chat_cache_key(self.user1.id, self.user2.id)
            self.assertIsNone(cache.get(cache_key))

    def test_message_created_without_notification_failure(self):
        """Test that message creation survives a notification *dispatch* failure
        (e.g. broker down at .delay() time), not just a failure inside the task."""
        with patch('chat.services.send_notification.delay', side_effect=Exception("Notification failed")):
            message = MessageService.send_message(self.user1, self.user2, "Hello")

            self.assertTrue(Message.objects.filter(id=message.id).exists())
            self.assertEqual(message.text, "Hello")

    def test_cache_holds_latest_message_after_send(self):
        """Test that cache stores the latest message."""
        cache.clear()

        message = MessageService.send_message(self.user1, self.user2, "Consistency check")

        # TransactionTestCase performs real commits, so the on_commit callback
        # in MessageService already ran synchronously by the time send_message
        # returns. This call is a no-op safety net if that ever changes.
        connection.run_and_clear_commit_hooks()

        cache_key = chat_cache_key(self.user1.id, self.user2.id)
        cached = cache.get(cache_key)
        self.assertIsNotNone(cached)
        self.assertEqual(cached['last_message'], "Consistency check")
        self.assertEqual(cached['message_id'], message.id)

    def test_message_retrieval_with_select_related(self):
        """Test that messages are retrieved with optimization."""
        for i in range(5):
            Message.objects.create(
                sender=self.user1,
                receiver=self.user2,
                text=f"Message {i}"
            )

        messages = MessageService.get_messages(self.user1, self.user2, limit=3)

        self.assertEqual(len(messages), 3)
        self.assertEqual(messages[0].text, "Message 4")  # Latest first

    def test_chat_preview_uses_cache(self):
        """Test that chat preview uses cache."""
        cache.clear()

        MessageService.send_message(self.user1, self.user2, "Preview test")
        connection.run_and_clear_commit_hooks()

        preview = MessageService.get_chat_preview(self.user1, self.user2)

        self.assertEqual(preview['last_message'], "Preview test")
        self.assertEqual(preview['sender_id'], self.user1.id)

    def test_cache_key_consistent_with_different_users(self):
        """Test cache key works with different user ID pairs."""
        pairs = [(1, 2), (2, 1), (5, 10), (10, 5), (100, 50)]
        for a, b in pairs:
            key1 = chat_cache_key(a, b)
            key2 = chat_cache_key(b, a)
            self.assertEqual(key1, key2)
            expected = f"chat_{min(a, b)}_{max(a, b)}"
            self.assertEqual(key1, expected)

    def test_message_delivery_status_update(self):
        """Test that delivery status is updated."""
        message = MessageService.send_message(self.user1, self.user2, "Status test")

        # Initially sent
        self.assertEqual(message.delivery_status, 'sent')

        # Simulate delivery
        message.delivery_status = 'delivered'
        message.delivered_at = timezone.now()
        message.save()

        updated = Message.objects.get(id=message.id)
        self.assertEqual(updated.delivery_status, 'delivered')
        self.assertIsNotNone(updated.delivered_at)

    def test_multiple_messages_cache(self):
        """Test that cache holds the latest of multiple messages."""
        cache.clear()

        messages = []
        for i in range(3):
            msg = MessageService.send_message(self.user1, self.user2, f"Message {i}")
            messages.append(msg)
            connection.run_and_clear_commit_hooks()

        cache_key = chat_cache_key(self.user1.id, self.user2.id)
        cached = cache.get(cache_key)
        self.assertEqual(cached['last_message'], "Message 2")
        self.assertEqual(cached['message_id'], messages[2].id)

    def test_notification_with_retry(self):
        """Test that a transient cache failure inside send_message doesn't
        prevent the message from being created (cache is best-effort)."""
        call_count = 0

        def mock_cache_set(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("Cache down")
            return True

        with patch('chat.services.cache.set', side_effect=mock_cache_set):
            message = MessageService.send_message(self.user1, self.user2, "Retry test")
            self.assertTrue(Message.objects.filter(id=message.id).exists())