from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse

from teams.models import Team


class Competition(models.Model):
    class Format(models.TextChoices):
        LEAGUE = "league", "リーグ戦"
        TOURNAMENT = "tournament", "トーナメント"

    name = models.CharField("大会名", max_length=100)
    format = models.CharField(
        "形式", max_length=20, choices=Format.choices, default=Format.LEAGUE
    )
    start_date = models.DateField("開始日", null=True, blank=True)
    end_date = models.DateField("終了日", null=True, blank=True)
    points_win = models.PositiveSmallIntegerField("勝ちの勝点", default=3)
    points_draw = models.PositiveSmallIntegerField("引分の勝点", default=1)
    points_loss = models.PositiveSmallIntegerField("負けの勝点", default=0)
    description = models.TextField("説明", blank=True)
    teams = models.ManyToManyField(
        Team, through="Entry", related_name="competitions", blank=True
    )

    class Meta:
        ordering = ["-start_date", "-id"]
        verbose_name = "大会"
        verbose_name_plural = "大会"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("competitions:competition_detail", args=[self.pk])

    def clean(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError({"end_date": "終了日は開始日以降にしてください。"})


class Entry(models.Model):
    competition = models.ForeignKey(
        Competition, on_delete=models.CASCADE, related_name="entries"
    )
    team = models.ForeignKey(
        Team, verbose_name="チーム", on_delete=models.CASCADE, related_name="entries"
    )
    seed = models.PositiveSmallIntegerField("シード（組み順）", null=True, blank=True)

    class Meta:
        ordering = ["seed", "team__name"]
        verbose_name = "参加チーム"
        verbose_name_plural = "参加チーム"
        constraints = [
            models.UniqueConstraint(
                fields=["competition", "team"], name="unique_entry_per_competition"
            )
        ]

    def __str__(self):
        return f"{self.competition} / {self.team}"


class Match(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "予定"
        FINISHED = "finished", "終了"

    class Slot(models.TextChoices):
        HOME = "home", "ホーム"
        AWAY = "away", "アウェイ"

    competition = models.ForeignKey(
        Competition, on_delete=models.CASCADE, related_name="matches"
    )
    round = models.PositiveSmallIntegerField("節／回戦", default=1)
    home_team = models.ForeignKey(
        Team,
        verbose_name="ホーム",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="home_matches",
    )
    away_team = models.ForeignKey(
        Team,
        verbose_name="アウェイ",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="away_matches",
    )
    home_score = models.PositiveIntegerField("ホームの得点", null=True, blank=True)
    away_score = models.PositiveIntegerField("アウェイの得点", null=True, blank=True)
    played_at = models.DateTimeField("日時", null=True, blank=True)
    status = models.CharField(
        "状態", max_length=20, choices=Status.choices, default=Status.SCHEDULED
    )
    # トーナメント用：勝者が進む次の試合と、そこでの枠（ホーム／アウェイ）
    next_match = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="previous_matches",
    )
    next_slot = models.CharField(max_length=10, choices=Slot.choices, blank=True)
    bracket_position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["round", "bracket_position", "played_at", "id"]
        verbose_name = "試合"
        verbose_name_plural = "試合"

    def __str__(self):
        home = self.home_team or "未定"
        away = self.away_team or "未定"
        return f"{self.round_label} {home} vs {away}"

    def get_absolute_url(self):
        return self.competition.get_absolute_url()

    @property
    def is_finished(self):
        return self.status == self.Status.FINISHED

    @property
    def winner(self):
        if not self.is_finished or self.home_score == self.away_score:
            return None
        return self.home_team if self.home_score > self.away_score else self.away_team

    @property
    def round_label(self):
        if self.competition.format == Competition.Format.TOURNAMENT:
            total = self.competition.matches.aggregate(models.Max("round"))[
                "round__max"
            ]
            remaining = (total or self.round) - self.round
            names = {0: "決勝", 1: "準決勝", 2: "準々決勝"}
            return names.get(remaining, f"{self.round}回戦")
        return f"第{self.round}節"


class PlayerStat(models.Model):
    """選手の試合ごとの記録（得点・ポイント）"""

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="player_stats")
    player = models.ForeignKey(
        "teams.Player",
        verbose_name="選手",
        on_delete=models.CASCADE,
        related_name="stats",
    )
    points = models.PositiveIntegerField("得点", default=0)

    class Meta:
        ordering = ["match__round", "player__name"]
        verbose_name = "選手記録"
        verbose_name_plural = "選手記録"
        constraints = [
            models.UniqueConstraint(
                fields=["match", "player"], name="unique_player_stat_per_match"
            )
        ]

    def __str__(self):
        return f"{self.player} {self.points}点（{self.match}）"
