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
