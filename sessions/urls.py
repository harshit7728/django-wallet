
from django.urls import path

from sessions.views import (
    SessionCreateView,
    SessionAssignView,
    SessionAcceptView,
    SessionStartView,
    SessionEndView,SessionBillingView
)


urlpatterns = [
    path("", SessionCreateView.as_view(), name="session-create"),

    path(
        "<int:pk>/assign/",
        SessionAssignView.as_view(),
        name="session-assign",
    ),

    path(
        "<int:pk>/accept/",
        SessionAcceptView.as_view(),
        name="session-accept",
    ),

    path(
        "<int:pk>/start/",
        SessionStartView.as_view(),
        name="session-start",
    ),

    path(
        "<int:pk>/end/",
        SessionEndView.as_view(),
        name="session-end",
    ),
    path(
    "<int:pk>/bill/",
    SessionBillingView.as_view(),
    name="session-billing",
),
]
