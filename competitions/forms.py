from django import forms

from teams.models import Player, Team

from .models import Competition, Entry, Match, PlayerStat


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


class MatchForm(forms.ModelForm):
    """試合の登録・結果入力。

    両チームの得点が入っていれば「終了」、両方空なら「予定」として保存する。
    """

    class Meta:
        model = Match
        fields = [
            "round",
            "home_team",
            "away_team",
            "played_at",
            "home_score",
            "away_score",
        ]
        widgets = {
            "played_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }

    def __init__(self, *args, competition, **kwargs):
        super().__init__(*args, **kwargs)
        self.competition = competition
        teams = Team.objects.filter(entries__competition=competition)
        self.fields["home_team"].queryset = teams
        self.fields["away_team"].queryset = teams
        if competition.format == Competition.Format.TOURNAMENT:
            # トーナメントの組み合わせは自動で決まるので変更させない
            for name in ["round", "home_team", "away_team"]:
                self.fields[name].disabled = True
        else:
            self.fields["home_team"].required = True
            self.fields["away_team"].required = True

    def clean(self):
        cleaned = super().clean()
        home = cleaned.get("home_team")
        away = cleaned.get("away_team")
        home_score = cleaned.get("home_score")
        away_score = cleaned.get("away_score")

        if home and away and home == away:
            raise forms.ValidationError("ホームとアウェイに同じチームは選べません。")
        if (home_score is None) != (away_score is None):
            raise forms.ValidationError("得点は両チームとも入力してください（未実施なら両方空欄）。")

        finished = home_score is not None
        if finished and self.competition.format == Competition.Format.TOURNAMENT:
            if not (home and away):
                raise forms.ValidationError("対戦相手が決まっていない試合の結果は入力できません。")
            if home_score == away_score:
                raise forms.ValidationError(
                    "トーナメントでは引き分けにできません（PK戦などは最終スコアに含めてください）。"
                )
            next_match = self.instance.next_match
            if next_match and next_match.is_finished:
                old_winner = self.instance.winner
                new_winner = home if home_score > away_score else away
                if old_winner != new_winner:
                    raise forms.ValidationError(
                        "次の試合の結果が入力済みのため、勝者が変わる修正はできません。"
                    )
        return cleaned

    def save(self, commit=True):
        match = super().save(commit=False)
        match.competition = self.competition
        match.status = (
            Match.Status.FINISHED
            if match.home_score is not None
            else Match.Status.SCHEDULED
        )
        if commit:
            match.save()
        return match


class PlayerStatForm(forms.ModelForm):
    class Meta:
        model = PlayerStat
        fields = ["player", "points"]


class BasePlayerStatFormSet(forms.BaseInlineFormSet):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 出場した2チームの選手だけを選べるようにする
        match = self.instance
        players = Player.objects.filter(
            team_id__in=[match.home_team_id, match.away_team_id]
        ).select_related("team")
        for form in self.forms:
            form.fields["player"].queryset = players
            form.fields["player"].label_from_instance = (
                lambda p: f"{p.name}（{p.team.name}）"
            )

    def clean(self):
        super().clean()
        seen = set()
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            player = form.cleaned_data.get("player")
            if player in seen:
                raise forms.ValidationError("同じ選手が2回入力されています。")
            if player:
                seen.add(player)


PlayerStatFormSet = forms.inlineformset_factory(
    Match,
    PlayerStat,
    form=PlayerStatForm,
    formset=BasePlayerStatFormSet,
    extra=3,
    can_delete=True,
)
