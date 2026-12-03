from django.test import TestCase

from config.testing import LoggedInTestCase
from django.urls import reverse

from .models import Player, Team


class TeamCrudTests(LoggedInTestCase):
    def test_T01_create_team_shows_in_list(self):
        res = self.client.post(reverse("teams:team_create"), {"name": "Aチーム"})
        team = Team.objects.get(name="Aチーム")
        self.assertRedirects(res, team.get_absolute_url())
        self.assertContains(self.client.get(reverse("teams:team_list")), "Aチーム")

    def test_T02_blank_name_is_rejected(self):
        res = self.client.post(reverse("teams:team_create"), {"name": ""})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Team.objects.exists())

    def test_T03_duplicate_name_is_rejected(self):
        Team.objects.create(name="Aチーム")
        res = self.client.post(reverse("teams:team_create"), {"name": "Aチーム"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(Team.objects.count(), 1)

    def test_update_and_delete(self):
        team = Team.objects.create(name="Aチーム")
        self.client.post(reverse("teams:team_update", args=[team.pk]), {"name": "Bチーム"})
        team.refresh_from_db()
        self.assertEqual(team.name, "Bチーム")
        self.client.post(reverse("teams:team_delete", args=[team.pk]))
        self.assertFalse(Team.objects.exists())

    def test_deleting_team_keeps_players(self):
        team = Team.objects.create(name="Aチーム")
        player = Player.objects.create(name="山田", team=team)
        team.delete()
        player.refresh_from_db()
        self.assertIsNone(player.team)


class PlayerCrudTests(LoggedInTestCase):
    def test_create_player_in_team(self):
        team = Team.objects.create(name="Aチーム")
        self.client.post(
            reverse("teams:player_create"), {"name": "山田", "team": team.pk, "number": 10}
        )
        self.assertEqual(team.players.get().name, "山田")
        self.assertContains(self.client.get(team.get_absolute_url()), "山田")

    def test_team_is_prefilled_from_query(self):
        team = Team.objects.create(name="Aチーム")
        res = self.client.get(reverse("teams:player_create") + f"?team={team.pk}")
        self.assertEqual(str(res.context["form"].initial["team"]), str(team.pk))


class ProtectedDeleteTests(LoggedInTestCase):
    def test_team_with_matches_cannot_be_deleted(self):
        from competitions.models import Competition, Match

        a = Team.objects.create(name="A")
        b = Team.objects.create(name="B")
        competition = Competition.objects.create(name="L")
        Match.objects.create(competition=competition, home_team=a, away_team=b)
        res = self.client.post(reverse("teams:team_delete", args=[a.pk]))
        self.assertRedirects(res, a.get_absolute_url())
        self.assertTrue(Team.objects.filter(pk=a.pk).exists())
