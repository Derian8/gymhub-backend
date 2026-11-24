from django.urls import path
from .contactos_seguimiento import ContactosSeguimientoView
from .views import (
    AIChatContextView,
    AIChatHistoryView,
    AIChatSendMessageView,
    AIChatView,
    AgenteAdministracionView,
)

urlpatterns = [
    path('ai-chat/contactos-seguimiento/', ContactosSeguimientoView.as_view(), name='contactos-seguimiento'),
    path('ai-chat/', AIChatView.as_view(), name='ai-chat'),
    path('ai-chat/send-message/', AIChatSendMessageView.as_view(), name='ai-chat-send-message'),
    path('ai-chat/history/', AIChatHistoryView.as_view(), name='ai-chat-history'),
    path('ai-chat/context/', AIChatContextView.as_view(), name='ai-chat-context'),
    path('ai-chat/agente-administracion/', AgenteAdministracionView.as_view(), name='ai-admin-agent'),
]
