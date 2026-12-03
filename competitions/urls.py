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
    path(
        "competitions/<int:pk>/matches/generate/",
        views.generate_matches,
        name="generate_matches",
    ),
    path(
        "competitions/<int:pk>/matches/reset/",
        views.reset_matches,
        name="reset_matches",
    ),
    path(
        "competitions/<int:competition_pk>/matches/new/",
        views.MatchCreateView.as_view(),
        name="match_create",
    ),
    path(
        "competitions/<int:competition_pk>/matches/<int:pk>/edit/",
        views.MatchUpdateView.as_view(),
        name="match_update",
    ),
    path(
        "competitions/<int:competition_pk>/matches/<int:pk>/delete/",
        views.MatchDeleteView.as_view(),
        name="match_delete",
    ),
]
