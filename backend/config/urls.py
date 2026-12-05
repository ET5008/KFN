from django.urls import include, path, re_path

from config.spa import spa

urlpatterns = [
    path("api/", include("api.urls")),
    # Everything else is the React app (served by Django so the App has one origin).
    re_path(r"^(?!api/).*$", spa),
]
