from django.urls import path

from .views import FarmingAssistantChatView


urlpatterns = [
    path("chat/", FarmingAssistantChatView.as_view(), name="chat"),
]
