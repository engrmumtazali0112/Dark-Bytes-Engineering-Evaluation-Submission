from django.urls import path
from . import views

urlpatterns = [
    path('messages/', views.send_message, name='send_message'),
    path('messages/<int:user1_id>/<int:user2_id>/', views.get_messages, name='get_messages'),
    path('messages/<int:user1_id>/<int:user2_id>/preview/', views.chat_preview, name='chat_preview'),
    path('performance/', views.performance_metrics, name='performance_metrics'),
    path('simulate_production_issue/', views.simulate_production_issue, name='simulate_production_issue'),
]
