from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views
from . import slack_views

router = DefaultRouter()
router.register("people", views.PersonViewSet, basename="person")

urlpatterns = [
    path("slack/", slack_views.status, name="slack-status"),
    path("slack/sync/", slack_views.sync, name="slack-sync"),
    path("slack/identities/<int:identity_id>/", slack_views.identity, name="slack-identity"),
    path("slack/encounters/<int:post_id>/", slack_views.encounter, name="slack-encounter"),
    path("slack/worker/", slack_views.worker, name="slack-worker"),
    path("rounds/preview/", views.preview_round, name="round-preview"),
    path("rounds/confirm/", views.confirm_round, name="round-confirm"),
    path("rounds/", views.list_rounds, name="round-list"),
    path("graph/", views.graph, name="graph"),
    path("health/", views.health, name="health"),
    *router.urls,
]
