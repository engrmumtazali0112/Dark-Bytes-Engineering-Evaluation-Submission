import logging

from celery import shared_task
from django.db import transaction
from django.core.cache import cache
from django.utils import timezone

from .models import Message, UserStatus
from .cache_utils import message_status_cache_key, user_status_cache_key

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, acks_late=True)
def send_notification(self, sender_id, receiver_id, message_id):
    """Send notification with retry + exponential backoff on failure."""
    try:
        from .services import NotificationService

        try:
            message = Message.objects.select_related('sender').get(id=message_id)
        except Message.DoesNotExist:
            logger.error(f"Message {message_id} not found")
            return

        NotificationService.send_push_notification(
            user_id=receiver_id,
            message=f"New message from {message.sender.username}",
            data={'message_id': message_id},
        )

        message.delivery_status = 'delivered'
        message.delivered_at = timezone.now()
        message.save(update_fields=['delivery_status', 'delivered_at'])

        # Cache is best-effort bookkeeping here — the notification already went
        # out and the DB is already updated, so a cache hiccup must NOT trigger
        # self.retry() below (that would resend a notification that already
        # succeeded).
        try:
            cache.set(message_status_cache_key(message_id), 'delivered', timeout=3600)
        except Exception as cache_exc:
            logger.warning(f"Cache update failed for message {message_id}: {cache_exc}")

        logger.info(f"Notification sent for message {message_id}")

    except Exception as e:
        logger.error(f"Notification failed for message {message_id}: {e}")
        raise self.retry(exc=e, countdown=2 ** self.request.retries)


@shared_task
def update_user_status(user_id):
    """Update user last-seen status — kept out of the hot request path."""
    try:
        with transaction.atomic():
            status, created = UserStatus.objects.get_or_create(
                user_id=user_id,
                defaults={'is_online': True},
            )
            if not created:
                status.is_online = True
                status.save(update_fields=['is_online', 'last_seen'])

            cache.set(user_status_cache_key(user_id), {
                'last_seen': status.last_seen.isoformat(),
                'is_online': status.is_online,
            }, timeout=300)
    except Exception as e:
        logger.error(f"Failed to update user status: {e}")


@shared_task
def cleanup_old_notifications():
    """Periodic cleanup task (runs nightly via celery beat)."""
    one_week_ago = timezone.now() - timezone.timedelta(days=7)

    old_messages = Message.objects.filter(
        delivered_at__lt=one_week_ago,
        delivery_status='delivered',
    )
    count = old_messages.count()
    if count:
        logger.info(f"Archiving {count} old messages")