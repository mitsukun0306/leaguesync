"""発表・動作確認用のサンプルデータを入れる： python manage.py load_demo"""

import random

from django.core.management.base import BaseCommand
from django.db import transaction

from competitions import services
from competitions.models import Competition, Entry, Match, PlayerStat
from teams.models import Player, Team

TEAMS = ["東京ファルコンズ", "大阪ベアーズ", "名古屋ドルフィンズ", "福岡ホークス", "札幌スノウズ", "仙台イーグルス"]
PLAYERS = ["佐藤", "鈴木", "高橋", "田中", "伊藤"]


class Command(BaseCommand):
    help = "サンプルのチーム・選手・リーグ戦・トーナメントを作成します"

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(2026)
        teams = []
        for name in TEAMS:
            team, _ = Team.objects.get_or_create(name=name)
            teams.append(team)
            for no, pname in enumerate(PLAYERS, start=1):
                Player.objects.get_or_create(
                    name=f"{pname}（{name[:2]}）", team=team, defaults={"number": no}
                )

        league, created = Competition.objects.get_or_create(name="2026 冬季リーグ（サンプル）")
        if created:
            for team in teams[:4]:
                Entry.objects.create(competition=league, team=team)
            services.generate_round_robin(league)
            for match in league.matches.filter(round__lte=2):
                self._finish(match, rng.randint(0, 4), rng.randint(0, 4), rng)

        cup, created = Competition.objects.get_or_create(
            name="新春カップ（サンプル）", defaults={"format": "tournament"}
        )
        if created:
            for seed, team in enumerate(teams, start=1):
                Entry.objects.create(competition=cup, team=team, seed=seed)
            services.generate_bracket(cup)
            for match in cup.matches.filter(round=1):
                hs = rng.randint(1, 4)
                self._finish(match, hs, rng.randint(0, hs - 1), rng)
                services.advance_winner(match)

        self.stdout.write(self.style.SUCCESS("サンプルデータを作成しました。"))

    def _finish(self, match, home_score, away_score, rng):
        match.home_score, match.away_score = home_score, away_score
        match.status = Match.Status.FINISHED
        match.save()
        for team, goals in [(match.home_team, home_score), (match.away_team, away_score)]:
            scorers = list(team.players.all())
            for _ in range(goals):
                player = rng.choice(scorers)
                stat, _ = PlayerStat.objects.get_or_create(match=match, player=player)
                stat.points += 1
                stat.save()
