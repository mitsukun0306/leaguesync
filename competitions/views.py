from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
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

from teams.models import Player, Team

from . import services
from .forms import CompetitionForm, EntryForm, MatchForm, PlayerStatFormSet
from .models import Competition, Entry, Match

FORM_TEMPLATE = "form.html"
DELETE_TEMPLATE = "confirm_delete.html"


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["competitions"] = Competition.objects.all()[:6]
        finished = Match.objects.filter(status=Match.Status.FINISHED)
        context["recent_matches"] = finished.select_related(
            "competition", "home_team", "away_team"
        ).order_by("-played_at", "-id")[:10]
        context["counts"] = {
            "competitions": Competition.objects.count(),
            "teams": Team.objects.count(),
            "players": Player.objects.count(),
            "matches": finished.count(),
        }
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
        context["finished_count"] = sum(1 for m in matches if m.is_finished)
        if self.object.format == Competition.Format.LEAGUE:
            context["standings"] = services.compute_standings(self.object)
        else:
            context["bracket"] = _bracket_rounds(matches)
            final = context["bracket"][-1]["matches"][-1] if context["bracket"] else None
            context["champion"] = final.winner if final else None
        return context


def _bracket_rounds(matches):
    """トーナメント表を回戦ごとの列に分ける。

    不戦勝で消えた1回戦の試合は None で埋めて、どの回戦も
    「前の回戦の半分の枠」になるようにする（線でつなぐため）。
    """
    rounds = {}
    for match in matches:
        rounds.setdefault(match.round, []).append(match)
    if not rounds:
        return []
    last = max(rounds)
    result = []
    for round_no, items in sorted(rounds.items()):
        slots = [None] * (2 ** (last - round_no))
        for match in items:
            pos = match.bracket_position
            if pos >= len(slots) or slots[pos] is not None:
                slots = items  # 手で追加した試合などで位置が合わないときはそのまま並べる
                break
            slots[pos] = match
        result.append({"label": items[0].round_label, "matches": slots})
    return result


class CompetitionCreateView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, CreateView):
    model = Competition
    form_class = CompetitionForm
    template_name = FORM_TEMPLATE
    success_message = "大会「%(name)s」を作成しました。"


class CompetitionUpdateView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, UpdateView):
    model = Competition
    form_class = CompetitionForm
    template_name = FORM_TEMPLATE
    success_message = "大会「%(name)s」を更新しました。"


class CompetitionDeleteView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, DeleteView):
    model = Competition
    template_name = DELETE_TEMPLATE
    success_url = reverse_lazy("competitions:competition_list")
    success_message = "大会を削除しました。"


@login_required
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


@login_required
@require_POST
def entry_remove(request, pk, entry_pk):
    entry = get_object_or_404(Entry, pk=entry_pk, competition_id=pk)
    team_name = str(entry.team)
    entry.delete()
    messages.success(request, f"「{team_name}」を参加チームから外しました。")
    return redirect("competitions:competition_detail", pk=pk)


# ---- 試合 ----
class MatchFormMixin(LoginRequiredMixin, ModelNameMixin):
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
    """試合結果と、選手ごとの得点をまとめて保存する"""

    def get_queryset(self):
        return Match.objects.filter(competition=self.competition)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if "stat_formset" not in context and self.object.home_team_id:
            context["stat_formset"] = PlayerStatFormSet(instance=self.object)
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form = self.get_form()
        formset = (
            PlayerStatFormSet(request.POST, instance=self.object)
            if self.object.home_team_id
            else None
        )
        if form.is_valid() and (formset is None or formset.is_valid()):
            response = self.form_valid(form)
            if formset is not None:
                formset.save()
            return response
        return self.render_to_response(
            self.get_context_data(form=form, stat_formset=formset)
        )


class MatchDeleteView(LoginRequiredMixin, ModelNameMixin, SuccessMessageMixin, DeleteView):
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


@login_required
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


@login_required
@require_POST
def reset_matches(request, pk):
    competition = get_object_or_404(Competition, pk=pk)
    services.reset_matches(competition)
    messages.success(request, "試合をすべて削除しました。")
    return redirect(competition)
