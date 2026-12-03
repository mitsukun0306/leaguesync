from django import forms

from teams.models import Team

from .models import Competition, Entry


class CompetitionForm(forms.ModelForm):
    class Meta:
        model = Competition
        fields = [
            "name",
            "format",
            "start_date",
            "end_date",
            "points_win",
            "points_draw",
            "points_loss",
            "description",
        ]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }


class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        fields = ["team", "seed"]

    def __init__(self, *args, competition, **kwargs):
        super().__init__(*args, **kwargs)
        self.competition = competition
        # まだ参加していないチームだけを選べるようにする
        self.fields["team"].queryset = Team.objects.exclude(
            entries__competition=competition
        )

    def save(self, commit=True):
        entry = super().save(commit=False)
        entry.competition = self.competition
        if commit:
            entry.save()
        return entry
