from django.contrib import admin
from .models import Message, UserStatus


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'sender', 'receiver', 'delivery_status', 'created_at')
    list_filter = ('delivery_status', 'created_at')
    search_fields = ('sender__username', 'receiver__username', 'text')
    ordering = ('-created_at',)


@admin.register(UserStatus)
class UserStatusAdmin(admin.ModelAdmin):
    list_display = ('user', 'is_online', 'last_seen')
    list_filter = ('is_online',)
