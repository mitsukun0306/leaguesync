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

from .forms import CompetitionForm, EntryForm
from .models import Competition, Entry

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
        return context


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
