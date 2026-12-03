from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.db.models import Count, Sum
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from config.mixins import ModelNameMixin

from .forms import PlayerForm, TeamForm
from competitions.services import team_record

from .models import Player, Team

FORM_TEMPLATE = "form.html"
DELETE_TEMPLATE = "confirm_delete.html"


# ---- チーム ----
class TeamListView(ListView):
    model = Team

    def get_queryset(self):
        return Team.objects.annotate(player_count=Count("players"))


class TeamDetailView(DetailView):
    model = Team

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["record"] = team_record(self.object)
        return context


class TeamCreateView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, CreateView):
    model = Team
    form_class = TeamForm
    template_name = FORM_TEMPLATE
    success_message = "チーム「%(name)s」を登録しました。"


class TeamUpdateView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, UpdateView):
    model = Team
    form_class = TeamForm
    template_name = FORM_TEMPLATE
    success_message = "チーム「%(name)s」を更新しました。"


class TeamDeleteView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, DeleteView):
    model = Team
    template_name = DELETE_TEMPLATE
    success_url = reverse_lazy("teams:team_list")
    success_message = "チームを削除しました。"

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                "試合の記録があるチームは削除できません。先に大会の試合を削除してください。",
            )
            return redirect(self.object)


# ---- 選手 ----
class PlayerListView(ListView):
    model = Player

    def get_queryset(self):
        return Player.objects.select_related("team").annotate(
            appearances=Count("stats"), total_points=Sum("stats__points")
        )


class PlayerDetailView(DetailView):
    model = Player

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        stats = self.object.stats.select_related(
            "match__competition", "match__home_team", "match__away_team"
        ).order_by("-match__played_at", "-match__id")
        context["stats"] = stats
        context["total_points"] = sum(s.points for s in stats)
        return context


class PlayerCreateView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, CreateView):
    model = Player
    form_class = PlayerForm
    template_name = FORM_TEMPLATE
    success_message = "選手「%(name)s」を登録しました。"

    def get_initial(self):
        # チーム詳細の「選手を追加」から来たときは所属チームを入れておく
        initial = super().get_initial()
        if "team" in self.request.GET:
            initial["team"] = self.request.GET["team"]
        return initial


class PlayerUpdateView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, UpdateView):
    model = Player
    form_class = PlayerForm
    template_name = FORM_TEMPLATE
    success_message = "選手「%(name)s」を更新しました。"


class PlayerDeleteView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, DeleteView):
    model = Player
    template_name = DELETE_TEMPLATE
    success_url = reverse_lazy("teams:player_list")
    success_message = "選手を削除しました。"
