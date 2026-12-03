from django.urls import path

from . import views

app_name = "competitions"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path(
        "competitions/", views.CompetitionListView.as_view(), name="competition_list"
    ),
    path(
        "competitions/new/",
        views.CompetitionCreateView.as_view(),
        name="competition_create",
    ),
    path(
        "competitions/<int:pk>/",
        views.CompetitionDetailView.as_view(),
        name="competition_detail",
    ),
    path(
        "competitions/<int:pk>/edit/",
        views.CompetitionUpdateView.as_view(),
        name="competition_update",
    ),
    path(
        "competitions/<int:pk>/delete/",
        views.CompetitionDeleteView.as_view(),
        name="competition_delete",
    ),
    path("competitions/<int:pk>/entries/add/", views.entry_add, name="entry_add"),
    path(
        "competitions/<int:pk>/entries/<int:entry_pk>/remove/",
        views.entry_remove,
        name="entry_remove",
    ),
]
