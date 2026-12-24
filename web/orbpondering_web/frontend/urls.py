"""Frontend URL routing."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("reading/", views.reading_view, name="reading-form"),
    path(
        "reading/<str:reading_date>/",
        views.reading_result_view,
        name="reading-result",
    ),
    path("sources/", views.sources_view, name="sources"),
]
