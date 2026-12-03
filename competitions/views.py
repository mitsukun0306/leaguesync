from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from config.mixins import ModelNameMixin

from . import services
from .forms import CompetitionForm, EntryForm, MatchForm
from .models import Competition, Entry, Match

FORM_TEMPLATE = "form.html"
DELETE_TEMPLATE = "confirm_delete.html"


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["competitions"] = Competition.objects.all()[:5]
        return context


class CompetitionListView(ListView):
    model = Competition


class CompetitionDetailView(DetailView):
    model = Competition

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["entries"] = self.object.entries.select_related("team")
        context["entry_form"] = EntryForm(competition=self.object)
        matches = self.object.matches.select_related("home_team", "away_team")
        context["matches"] = matches
        if self.object.format == Competition.Format.LEAGUE:
            context["standings"] = services.compute_standings(self.object)
        else:
            context["bracket"] = _bracket_rounds(matches)
        return context


def _bracket_rounds(matches):
    """トーナメント表を回戦ごとの列に分ける"""
    rounds = {}
    for match in matches:
        rounds.setdefault(match.round, []).append(match)
    return [
        {"label": items[0].round_label, "matches": items}
        for _, items in sorted(rounds.items())
    ]


class CompetitionCreateView(ModelNameMixin, SuccessMessageMixin, CreateView):
    model = Competition
    form_class = CompetitionForm
    template_name = FORM_TEMPLATE
    success_message = "大会「%(name)s」を作成しました。"


class CompetitionUpdateView(ModelNameMixin, SuccessMessageMixin, UpdateView):
    model = Competition
    form_class = CompetitionForm
    template_name = FORM_TEMPLATE
    success_message = "大会「%(name)s」を更新しました。"


class CompetitionDeleteView(ModelNameMixin, SuccessMessageMixin, DeleteView):
    model = Competition
    template_name = DELETE_TEMPLATE
    success_url = reverse_lazy("competitions:competition_list")
    success_message = "大会を削除しました。"


@require_POST
def entry_add(request, pk):
    competition = get_object_or_404(Competition, pk=pk)
    form = EntryForm(request.POST, competition=competition)
    if form.is_valid():
        entry = form.save()
        messages.success(request, f"「{entry.team}」を参加チームに追加しました。")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect(competition)


@require_POST
def entry_remove(request, pk, entry_pk):
    entry = get_object_or_404(Entry, pk=entry_pk, competition_id=pk)
    team_name = str(entry.team)
    entry.delete()
    messages.success(request, f"「{team_name}」を参加チームから外しました。")
    return redirect("competitions:competition_detail", pk=pk)


# ---- 試合 ----
class MatchFormMixin(ModelNameMixin):
    model = Match
    form_class = MatchForm
    template_name = "competitions/match_form.html"

    def get_competition(self):
        return get_object_or_404(Competition, pk=self.kwargs["competition_pk"])

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["competition"] = self.competition
        return kwargs

    def dispatch(self, request, *args, **kwargs):
        self.competition = self.get_competition()
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["competition"] = self.competition
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        services.advance_winner(self.object)
        messages.success(self.request, "試合を保存しました。")
        return response


class MatchCreateView(MatchFormMixin, CreateView):
    def get_competition(self):
        return get_object_or_404(
            Competition,
            pk=self.kwargs["competition_pk"],
            format=Competition.Format.LEAGUE,
        )

    def get_initial(self):
        last = self.competition.matches.order_by("-round").first()
        return {"round": last.round if last else 1}


class MatchUpdateView(MatchFormMixin, UpdateView):
    def get_queryset(self):
        return Match.objects.filter(competition=self.competition)


class MatchDeleteView(ModelNameMixin, SuccessMessageMixin, DeleteView):
    template_name = DELETE_TEMPLATE
    success_message = "試合を削除しました。"

    def get_queryset(self):
        # トーナメントの試合は表の形が崩れるので個別には消さない
        return Match.objects.filter(
            competition_id=self.kwargs["competition_pk"],
            competition__format=Competition.Format.LEAGUE,
        )

    def get_success_url(self):
        return self.object.competition.get_absolute_url()


@require_POST
def generate_matches(request, pk):
    competition = get_object_or_404(Competition, pk=pk)
    try:
        if competition.format == Competition.Format.LEAGUE:
            count = services.generate_round_robin(competition)
            messages.success(request, f"総当たりの日程を作成しました（{count}試合）。")
        else:
            services.generate_bracket(competition)
            messages.success(request, "トーナメント表を作成しました。")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect(competition)


@require_POST
def reset_matches(request, pk):
    competition = get_object_or_404(Competition, pk=pk)
    services.reset_matches(competition)
    messages.success(request, "試合をすべて削除しました。")
    return redirect(competition)
