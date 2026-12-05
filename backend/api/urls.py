from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("people", views.PersonViewSet, basename="person")

urlpatterns = [
    path("rounds/preview/", views.preview_round, name="round-preview"),
    path("rounds/confirm/", views.confirm_round, name="round-confirm"),
    path("rounds/", views.list_rounds, name="round-list"),
    path("graph/", views.graph, name="graph"),
    path("health/", views.health, name="health"),
    *router.urls,
]
