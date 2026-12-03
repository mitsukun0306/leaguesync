import datetime

from django.test import TestCase

from config.testing import LoggedInTestCase
from django.urls import reverse

from teams.models import Team

from .models import Competition, Entry


class CompetitionCrudTests(LoggedInTestCase):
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


class EntryTests(LoggedInTestCase):
    def setUp(self):
        super().setUp()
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


from . import services  # noqa: E402
from .models import Match  # noqa: E402


def make_competition(team_names, fmt="league", **kwargs):
    competition = Competition.objects.create(name="テスト大会", format=fmt, **kwargs)
    teams = []
    for i, name in enumerate(team_names, start=1):
        team = Team.objects.create(name=name)
        Entry.objects.create(competition=competition, team=team, seed=i)
        teams.append(team)
    return competition, teams


class MatchFormTests(LoggedInTestCase):
    def setUp(self):
        super().setUp()
        self.competition, (self.a, self.b, self.c) = make_competition(["A", "B", "C"])
        self.url = reverse("competitions:match_create", args=[self.competition.pk])

    def post(self, **data):
        base = {"round": 1, "home_team": self.a.pk, "away_team": self.b.pk}
        base.update(data)
        return self.client.post(self.url, base)

    def test_save_result_marks_finished(self):
        self.post(home_score=2, away_score=1)
        match = Match.objects.get()
        self.assertEqual(match.status, Match.Status.FINISHED)

    def test_without_scores_is_scheduled(self):
        self.post()
        self.assertEqual(Match.objects.get().status, Match.Status.SCHEDULED)

    def test_T04_same_team_is_rejected(self):
        res = self.post(away_team=self.a.pk)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Match.objects.exists())

    def test_T05_negative_score_is_rejected(self):
        res = self.post(home_score=-1, away_score=0)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Match.objects.exists())

    def test_only_one_score_is_rejected(self):
        res = self.post(home_score=1)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Match.objects.exists())

    def test_team_not_in_competition_is_rejected(self):
        outsider = Team.objects.create(name="X")
        res = self.post(away_team=outsider.pk)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Match.objects.exists())


class StandingsTests(LoggedInTestCase):
    def setUp(self):
        super().setUp()
        self.competition, (self.a, self.b, self.c) = make_competition(["A", "B", "C"])

    def add(self, home, away, hs, as_):
        Match.objects.create(
            competition=self.competition, home_team=home, away_team=away,
            home_score=hs, away_score=as_, status=Match.Status.FINISHED,
        )

    def test_T06_points_and_order(self):
        self.add(self.a, self.b, 2, 1)
        self.add(self.a, self.c, 1, 1)
        table = services.compute_standings(self.competition)
        self.assertEqual([r.team for r in table], [self.a, self.c, self.b])
        self.assertEqual([r.points for r in table], [4, 1, 0])
        self.assertEqual((table[0].won, table[0].drawn, table[0].goal_diff), (1, 1, 1))

    def test_T07_goal_difference_breaks_tie(self):
        self.add(self.a, self.c, 1, 0)
        self.add(self.b, self.c, 3, 0)
        table = services.compute_standings(self.competition)
        self.assertEqual(table[0].team, self.b)
        self.assertEqual((table[0].rank, table[1].rank), (1, 2))

    def test_scheduled_matches_are_ignored(self):
        Match.objects.create(competition=self.competition, home_team=self.a, away_team=self.b)
        self.assertTrue(all(r.played == 0 for r in services.compute_standings(self.competition)))

    def test_custom_points(self):
        self.competition.points_win = 2
        self.competition.save()
        self.add(self.a, self.b, 1, 0)
        self.assertEqual(services.compute_standings(self.competition)[0].points, 2)

    def test_empty_table_has_all_teams(self):
        table = services.compute_standings(self.competition)
        self.assertEqual(len(table), 3)
        self.assertTrue(all(r.rank == 1 for r in table))


class RoundRobinTests(LoggedInTestCase):
    def test_every_pair_plays_once(self):
        for n in [2, 3, 4, 5]:
            competition, teams = make_competition([f"T{n}-{i}" for i in range(n)])
            services.generate_round_robin(competition)
            pairs = {
                frozenset((m.home_team_id, m.away_team_id))
                for m in competition.matches.all()
            }
            self.assertEqual(competition.matches.count(), n * (n - 1) // 2)
            self.assertEqual(len(pairs), n * (n - 1) // 2)

    def test_no_team_plays_twice_in_a_round(self):
        competition, _ = make_competition([f"T{i}" for i in range(6)])
        services.generate_round_robin(competition)
        for round_no in range(1, 6):
            ids = []
            for m in competition.matches.filter(round=round_no):
                ids += [m.home_team_id, m.away_team_id]
            self.assertEqual(len(ids), len(set(ids)))

    def test_cannot_generate_twice(self):
        competition, _ = make_competition(["A", "B"])
        services.generate_round_robin(competition)
        with self.assertRaises(ValueError):
            services.generate_round_robin(competition)


class TournamentTests(LoggedInTestCase):
    def finish(self, match, hs, as_):
        url = reverse("competitions:match_update", args=[match.competition_id, match.pk])
        return self.client.post(url, {
            "home_score": hs, "away_score": as_,
            "player_stats-TOTAL_FORMS": 0, "player_stats-INITIAL_FORMS": 0,
        })

    def test_bracket_for_four_teams(self):
        competition, (a, b, c, d) = make_competition(["A", "B", "C", "D"], fmt="tournament")
        services.generate_bracket(competition)
        first = list(competition.matches.filter(round=1))
        self.assertEqual(len(first), 2)
        # 1位シード vs 4位シード、2位 vs 3位
        self.assertEqual({(m.home_team, m.away_team) for m in first}, {(a, d), (b, c)})
        self.assertEqual(competition.matches.get(round=2).round_label, "決勝")

    def test_T08_winner_advances(self):
        competition, (a, b, c, d) = make_competition(["A", "B", "C", "D"], fmt="tournament")
        services.generate_bracket(competition)
        m1 = competition.matches.get(round=1, home_team=a)
        self.finish(m1, 0, 3)
        final = competition.matches.get(round=2)
        self.assertEqual(final.home_team, d)

    def test_T09_draw_is_rejected(self):
        competition, _ = make_competition(["A", "B"], fmt="tournament")
        services.generate_bracket(competition)
        match = competition.matches.get()
        res = self.finish(match, 1, 1)
        self.assertEqual(res.status_code, 200)
        match.refresh_from_db()
        self.assertFalse(match.is_finished)

    def test_byes_for_top_seeds(self):
        competition, teams = make_competition(["A", "B", "C", "D", "E", "F"], fmt="tournament")
        services.generate_bracket(competition)
        self.assertEqual(competition.matches.filter(round=1).count(), 2)
        second_round_teams = set()
        for m in competition.matches.filter(round=2):
            second_round_teams |= {m.home_team, m.away_team}
        # シード1・2（A・B）は不戦勝で2回戦から
        self.assertIn(teams[0], second_round_teams)
        self.assertIn(teams[1], second_round_teams)
        self.assertEqual(competition.matches.count(), 5)

    def test_cannot_change_winner_after_next_match_finished(self):
        competition, (a, b, c, d) = make_competition(["A", "B", "C", "D"], fmt="tournament")
        services.generate_bracket(competition)
        m1 = competition.matches.get(round=1, home_team=a)
        m2 = competition.matches.get(round=1, home_team=b)
        self.finish(m1, 1, 0)
        self.finish(m2, 1, 0)
        self.finish(competition.matches.get(round=2), 2, 0)
        res = self.finish(m1, 0, 1)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(competition.matches.get(round=2).home_team, a)

    def test_detail_page_renders_bracket(self):
        competition, _ = make_competition(["A", "B", "C"], fmt="tournament")
        services.generate_bracket(competition)
        res = self.client.get(competition.get_absolute_url())
        self.assertContains(res, "決勝")


class PermissionTests(TestCase):
    """T10：未ログインでは編集できない"""

    def setUp(self):
        self.competition, (self.a, self.b) = make_competition(["A", "B"])
        self.match = Match.objects.create(
            competition=self.competition, home_team=self.a, away_team=self.b
        )

    def test_T10_edit_pages_redirect_to_login(self):
        urls = [
            reverse("competitions:competition_create"),
            reverse("competitions:competition_update", args=[self.competition.pk]),
            reverse("competitions:match_update", args=[self.competition.pk, self.match.pk]),
            reverse("teams:team_create"),
            reverse("teams:team_update", args=[self.a.pk]),
            reverse("teams:player_create"),
        ]
        for url in urls:
            res = self.client.get(url)
            self.assertRedirects(res, f"{reverse('login')}?next={url}")

    def test_post_actions_need_login(self):
        self.client.post(reverse("competitions:reset_matches", args=[self.competition.pk]))
        self.assertTrue(Match.objects.exists())

    def test_public_pages_hide_edit_buttons(self):
        res = self.client.get(self.competition.get_absolute_url())
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, "結果入力")
        self.assertContains(res, "ログイン")


class RecordTests(LoggedInTestCase):
    def setUp(self):
        super().setUp()
        self.league, (self.a, self.b) = make_competition(["A", "B"])
        for hs, as_ in [(2, 0), (1, 1), (0, 3)]:
            Match.objects.create(
                competition=self.league, home_team=self.a, away_team=self.b,
                home_score=hs, away_score=as_, status=Match.Status.FINISHED,
            )

    def test_team_record(self):
        record = services.team_record(self.a)["total"]
        self.assertEqual((record.played, record.won, record.drawn, record.lost), (3, 1, 1, 1))
        self.assertEqual((record.goals_for, record.goals_against), (3, 4))
        self.assertEqual(record.win_rate, 50.0)
        self.assertContains(self.client.get(self.b.get_absolute_url()), "大会別の成績")

    def test_player_points_saved_with_result(self):
        from teams.models import Player

        player = Player.objects.create(name="山田", team=self.a)
        match = self.league.matches.first()
        url = reverse("competitions:match_update", args=[self.league.pk, match.pk])
        data = {
            "round": 1, "home_team": self.a.pk, "away_team": self.b.pk,
            "home_score": 2, "away_score": 0,
            "player_stats-TOTAL_FORMS": 3, "player_stats-INITIAL_FORMS": 0,
            "player_stats-0-player": player.pk, "player_stats-0-points": 2,
            # ブラウザと同じく、空の行も得点0で送られる
            "player_stats-1-points": 0, "player_stats-2-points": 0,
        }
        res = self.client.post(url, data)
        self.assertEqual(player.stats.get().points, 2)
        res = self.client.get(player.get_absolute_url())
        self.assertContains(res, "通算得点")

    def test_same_player_twice_is_rejected(self):
        from teams.models import Player

        player = Player.objects.create(name="山田", team=self.a)
        match = self.league.matches.first()
        url = reverse("competitions:match_update", args=[self.league.pk, match.pk])
        data = {
            "round": 1, "home_team": self.a.pk, "away_team": self.b.pk,
            "home_score": 2, "away_score": 0,
            "player_stats-TOTAL_FORMS": 2, "player_stats-INITIAL_FORMS": 0,
            "player_stats-0-player": player.pk, "player_stats-0-points": 1,
            "player_stats-1-player": player.pk, "player_stats-1-points": 1,
        }
        res = self.client.post(url, data)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(player.stats.exists())
