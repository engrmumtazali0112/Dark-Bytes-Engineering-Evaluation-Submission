import logging

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from django.core.cache import cache

from .services import MessageService, PerformanceMonitor

logger = logging.getLogger(__name__)


@api_view(['POST'])
def send_message(request):
    sender_id = request.data.get('sender_id')
    receiver_id = request.data.get('receiver_id')
    text = request.data.get('text')

    if not all([sender_id, receiver_id, text]):
        return Response({'error': 'Missing required fields'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        sender = User.objects.get(id=sender_id)
        receiver = User.objects.get(id=receiver_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)

    try:
        message = MessageService.send_message(sender, receiver, text)
    except Exception as e:
        logger.error(f"Error in send_message: {e}")
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return Response({
        'message_id': message.id,
        'status': 'sent',
        'timestamp': message.created_at.isoformat(),
    }, status=status.HTTP_201_CREATED)


@api_view(['GET'])
def get_messages(request, user1_id, user2_id):
    try:
        limit = int(request.GET.get('limit', 50))
        offset = int(request.GET.get('offset', 0))
        user1 = User.objects.get(id=user1_id)
        user2 = User.objects.get(id=user2_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    except ValueError:
        return Response({'error': 'Invalid limit/offset'}, status=status.HTTP_400_BAD_REQUEST)

    messages = MessageService.get_messages(user1, user2, limit, offset)

    return Response({
        'messages': [
            {
                'id': m.id,
                'sender_id': m.sender_id,
                'text': m.text,
                'timestamp': m.created_at.isoformat(),
                'status': m.delivery_status,
            }
            for m in messages
        ],
        'count': len(messages),
    })


@api_view(['GET'])
def chat_preview(request, user1_id, user2_id):
    try:
        user1 = User.objects.get(id=user1_id)
        user2 = User.objects.get(id=user2_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)

    return Response(MessageService.get_chat_preview(user1, user2))


@api_view(['GET'])
def performance_metrics(request):
    """Debugging endpoint for Scenario 1 — DB / cache / Redis health."""
    return Response({
        'db_performance': PerformanceMonitor.check_db_performance(),
        'cache_metrics': PerformanceMonitor.check_cache_metrics(),
        'redis_info': PerformanceMonitor.monitor_redis(),
    })


@api_view(['POST'])
def simulate_production_issue(request):
    """
    Scenario-1 style load simulation for local testing only.
    Deliberately lightweight — do not use as a real load generator, see
    scripts/load_test.py for that.
    """
    cache_key = "simulation_active"
    if cache.get(cache_key):
        queue_size = cache.get('celery_queue_size', 0) + 100
        cache.set('celery_queue_size', queue_size, timeout=3600)
        return Response({
            'simulation': True,
            'issues': {
                'db_cpu': 92,
                'response_time_ms': 8000,
                'celery_queue_size': queue_size,
            },
            'message': 'Production fire simulated — investigate DB queries',
        })

    cache.set(cache_key, True, timeout=60)
    return Response({'message': 'Simulation started'})
