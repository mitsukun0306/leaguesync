from django.db import models
from django.urls import reverse


class Team(models.Model):
    name = models.CharField("チーム名", max_length=50, unique=True)
    short_name = models.CharField("略称", max_length=10, blank=True)
    description = models.TextField("紹介", blank=True)
    created_at = models.DateTimeField("登録日時", auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "チーム"
        verbose_name_plural = "チーム"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("teams:team_detail", args=[self.pk])


class Player(models.Model):
    team = models.ForeignKey(
        Team,
        verbose_name="所属チーム",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="players",
    )
    name = models.CharField("選手名", max_length=50)
    number = models.PositiveIntegerField("背番号", null=True, blank=True)
    position = models.CharField("ポジション", max_length=30, blank=True)

    class Meta:
        ordering = ["team__name", "number", "name"]
        verbose_name = "選手"
        verbose_name_plural = "選手"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("teams:player_detail", args=[self.pk])
