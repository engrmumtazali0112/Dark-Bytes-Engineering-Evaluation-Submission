import logging

from django.db import transaction, connection
from django.db.models import Q
from django.core.cache import cache
from django.utils import timezone

from .models import Message
from .cache_utils import chat_cache_key, user_status_cache_key
from .tasks import send_notification

logger = logging.getLogger(__name__)


class MessageService:
    """
    Message handling service.

    Fixes applied vs. the original Scenario 2 snippet:
      1. Order-independent cache key (see cache_utils.chat_cache_key).
      2. cache.set() + notification dispatch deferred with transaction.on_commit()
         so they never fire on a message that hasn't actually been committed.
      3. cache.set() wrapped in try/except — cache is best-effort, DB stays the
         source of truth.
      4. send_notification.delay() itself is also guarded — a broker/dispatch
         failure must not crash a request whose message already committed.
      5. Notification processing retries are handled at the task level (tasks.py).
    """

    CACHE_TTL = 86400  # 24 hours

    @classmethod
    def send_message(cls, sender, receiver, text):
        with transaction.atomic():
            message = Message.objects.create(
                sender=sender,
                receiver=receiver,
                text=text,
                delivery_status='sent',
            )

            def _after_commit(message_id=message.id):
                cache_key = cls._get_cache_key(sender.id, receiver.id)
                try:
                    cache.set(cache_key, {
                        'last_message': text,
                        'message_id': message_id,
                        'sender_id': sender.id,
                        'timestamp': timezone.now().isoformat(),
                    }, timeout=cls.CACHE_TTL)
                except Exception as e:
                    logger.error(f"Cache operation failed: {e}")

                try:
                    cache.set(user_status_cache_key(sender.id), {
                        'last_active': timezone.now().isoformat(),
                    }, timeout=300)
                except Exception as e:
                    logger.error(f"User status cache update failed: {e}")

                # Only dispatched once the row is guaranteed visible to the worker.
                # Guarded separately from the cache writes above: a broker/dispatch
                # failure here (e.g. Redis down) must not crash a request whose
                # message was already successfully saved and committed.
                try:
                    send_notification.delay(sender.id, receiver.id, message_id)
                except Exception as e:
                    logger.error(f"Failed to dispatch notification task: {e}")

            transaction.on_commit(_after_commit)

        return message

    @classmethod
    def _get_cache_key(cls, user1_id, user2_id):
        return chat_cache_key(user1_id, user2_id)

    @classmethod
    def get_messages(cls, user1, user2, limit=50, offset=0):
        """Optimized query: select_related + only() to avoid N+1s."""
        messages = Message.objects.filter(
            Q(sender=user1, receiver=user2) | Q(sender=user2, receiver=user1)
        ).select_related('sender', 'receiver').only(
            'id', 'sender_id', 'receiver_id', 'text', 'created_at', 'delivery_status'
        ).order_by('-created_at')[offset:offset + limit]

        return list(messages)

    @classmethod
    def get_chat_preview(cls, user1, user2):
        cache_key = cls._get_cache_key(user1.id, user2.id)
        cached_data = cache.get(cache_key)
        if cached_data:
            return cached_data

        last_message = Message.objects.filter(
            Q(sender=user1, receiver=user2) | Q(sender=user2, receiver=user1)
        ).only('text', 'created_at', 'sender_id').first()

        result = {
            'last_message': last_message.text if last_message else '',
            'timestamp': last_message.created_at.isoformat() if last_message else '',
            'sender_id': last_message.sender_id if last_message else None,
        }
        cache.set(cache_key, result, timeout=cls.CACHE_TTL)
        return result


class NotificationService:
    """Minimal notification stub — swap in FCM/APNs/webhook in production."""

    @staticmethod
    def send_push_notification(user_id, message, data=None):
        logger.info(f"[notification] -> user {user_id}: {message} ({data or {}})")
        return True


class PerformanceMonitor:
    """Performance monitoring utilities used for Scenario 1 debugging."""

    @staticmethod
    def check_db_performance():
        """Requires the pg_stat_statements extension enabled on Postgres."""
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT query, calls, mean_time, max_time, rows
                    FROM pg_stat_statements
                    WHERE query ILIKE '%chat_message%'
                    ORDER BY mean_time DESC
                    LIMIT 10;
                """)
                return cursor.fetchall()
        except Exception as e:
            logger.warning(f"pg_stat_statements unavailable: {e}")
            return []

    @staticmethod
    def check_cache_metrics():
        return {
            'hit_ratio': cache.get('cache_hit_ratio', 0),
            'miss_count': cache.get('cache_miss_count', 0),
            'hit_count': cache.get('cache_hit_count', 0),
        }

    @staticmethod
    def monitor_redis():
        try:
            from django_redis import get_redis_connection
            conn = get_redis_connection("default")
            info = conn.info()
            return {
                'connected_clients': info.get('connected_clients'),
                'used_memory': info.get('used_memory_human'),
                'total_commands_processed': info.get('total_commands_processed'),
                'keyspace_hits': info.get('keyspace_hits'),
                'keyspace_misses': info.get('keyspace_misses'),
            }
        except Exception as e:
            logger.warning(f"Redis monitoring unavailable: {e}")
            return {}