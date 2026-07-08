"""
Cache key helpers.

The original Scenario 2 bug used f"chat_{sender}_{receiver}" which produces a
DIFFERENT key depending on who sent the last message, so a lookup from the
other participant's side would miss it. All chat cache keys must be built
from a sorted, order-independent pair of user IDs.
"""


def chat_cache_key(user1_id, user2_id):
    """Deterministic, order-independent cache key for a 1:1 conversation."""
    a, b = sorted([int(user1_id), int(user2_id)])
    return f"chat_{a}_{b}"


def user_status_cache_key(user_id):
    return f"user_status_{user_id}"


def message_status_cache_key(message_id):
    return f"message_status_{message_id}"
