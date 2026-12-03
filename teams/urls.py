from django.urls import path

from . import views

app_name = "teams"

urlpatterns = [
    path("teams/", views.TeamListView.as_view(), name="team_list"),
    path("teams/new/", views.TeamCreateView.as_view(), name="team_create"),
    path("teams/<int:pk>/", views.TeamDetailView.as_view(), name="team_detail"),
    path("teams/<int:pk>/edit/", views.TeamUpdateView.as_view(), name="team_update"),
    path("teams/<int:pk>/delete/", views.TeamDeleteView.as_view(), name="team_delete"),
    path("players/", views.PlayerListView.as_view(), name="player_list"),
    path("players/new/", views.PlayerCreateView.as_view(), name="player_create"),
    path("players/<int:pk>/", views.PlayerDetailView.as_view(), name="player_detail"),
    path(
        "players/<int:pk>/edit/", views.PlayerUpdateView.as_view(), name="player_update"
    ),
    path(
        "players/<int:pk>/delete/",
        views.PlayerDeleteView.as_view(),
        name="player_delete",
    ),
]
