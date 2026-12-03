from django.urls import path

from .views import PairMessageRead, PairMessages, PairMessageUnread
from .views import ChatList, NotificationCount, NotificationList, NotificationRead

urlpatterns = [
    path("chats/", ChatList.as_view()),
    path("notifications/", NotificationList.as_view()),
    path("notifications/unread/", NotificationCount.as_view()),
    path("notifications/read-all/", NotificationRead.as_view()),
    path("notifications/<int:pk>/read/", NotificationRead.as_view()),
    path("mentoring/pairs/<int:pair_id>/messages/", PairMessages.as_view(), name="pair-messages"),
    path("mentoring/pairs/<int:pair_id>/messages/read/", PairMessageRead.as_view(), name="pair-messages-read"),
    path("mentoring/pairs/<int:pair_id>/messages/unread/", PairMessageUnread.as_view(), name="pair-messages-unread"),
]
