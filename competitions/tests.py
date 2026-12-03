import datetime

from django.test import TestCase
from django.urls import reverse

from teams.models import Team

from .models import Competition, Entry


class CompetitionCrudTests(TestCase):
    def test_create_league_with_custom_points(self):
        self.client.post(
            reverse("competitions:competition_create"),
            {
                "name": "冬季リーグ",
                "format": "league",
                "points_win": 2,
                "points_draw": 1,
                "points_loss": 0,
            },
        )
        competition = Competition.objects.get()
        self.assertEqual(competition.points_win, 2)

    def test_end_before_start_is_rejected(self):
        res = self.client.post(
            reverse("competitions:competition_create"),
            {
                "name": "冬季リーグ",
                "format": "league",
                "start_date": "2026-12-20",
                "end_date": "2026-12-10",
                "points_win": 3,
                "points_draw": 1,
                "points_loss": 0,
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Competition.objects.exists())


class EntryTests(TestCase):
    def setUp(self):
        self.competition = Competition.objects.create(
            name="冬季リーグ", start_date=datetime.date(2026, 12, 1)
        )
        self.team = Team.objects.create(name="Aチーム")

    def test_add_and_remove_entry(self):
        url = reverse("competitions:entry_add", args=[self.competition.pk])
        self.client.post(url, {"team": self.team.pk})
        entry = Entry.objects.get()
        self.assertContains(self.client.get(self.competition.get_absolute_url()), "Aチーム")
        self.client.post(
            reverse("competitions:entry_remove", args=[self.competition.pk, entry.pk])
        )
        self.assertFalse(Entry.objects.exists())

    def test_same_team_cannot_join_twice(self):
        Entry.objects.create(competition=self.competition, team=self.team)
        url = reverse("competitions:entry_add", args=[self.competition.pk])
        self.client.post(url, {"team": self.team.pk})
        self.assertEqual(Entry.objects.count(), 1)

    def test_pages_render(self):
        for name in ["competitions:home", "competitions:competition_list",
                     "teams:team_list", "teams:player_list"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
