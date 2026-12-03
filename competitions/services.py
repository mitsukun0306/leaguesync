"""順位表の計算・リーグ日程の作成・トーナメント表の作成と勝ち上がり"""

from dataclasses import dataclass, field

from django.db import transaction

from .models import Competition, Match


# ------------------------------------------------------------------
# 順位表
# ------------------------------------------------------------------
@dataclass
class StandingRow:
    team: object
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0
    rank: int = field(default=0)

    @property
    def goal_diff(self):
        return self.goals_for - self.goals_against

    def sort_key(self):
        return (-self.points, -self.goal_diff, -self.goals_for)


def compute_standings(competition):
    """終了した試合から順位表を計算する（DBには保存しない）。

    並び順：勝点 → 得失点差 → 総得点。3つとも同じなら同順位。
    """
    rows = {
        entry.team_id: StandingRow(team=entry.team)
        for entry in competition.entries.select_related("team")
    }
    finished = competition.matches.filter(status=Match.Status.FINISHED)
    for match in finished:
        home = rows.get(match.home_team_id)
        away = rows.get(match.away_team_id)
        if home is None or away is None:
            continue  # 参加チームから外されたチームの試合は数えない
        _apply_result(competition, home, match.home_score, match.away_score)
        _apply_result(competition, away, match.away_score, match.home_score)

    table = sorted(rows.values(), key=lambda r: (*r.sort_key(), r.team.name))
    for i, row in enumerate(table):
        if i > 0 and row.sort_key() == table[i - 1].sort_key():
            row.rank = table[i - 1].rank
        else:
            row.rank = i + 1
    return table


def _apply_result(competition, row, scored, conceded):
    row.played += 1
    row.goals_for += scored
    row.goals_against += conceded
    if scored > conceded:
        row.won += 1
        row.points += competition.points_win
    elif scored == conceded:
        row.drawn += 1
        row.points += competition.points_draw
    else:
        row.lost += 1
        row.points += competition.points_loss


# ------------------------------------------------------------------
# リーグ日程（総当たり）
# ------------------------------------------------------------------
@transaction.atomic
def generate_round_robin(competition):
    """参加チームの総当たり日程を作る（サークル法）。作成した試合数を返す。"""
    teams = [entry.team for entry in competition.entries.select_related("team")]
    if len(teams) < 2:
        raise ValueError("参加チームが2チーム以上必要です。")
    if competition.matches.exists():
        raise ValueError("すでに試合があります。日程を作り直すには試合をリセットしてください。")

    if len(teams) % 2 == 1:
        teams.append(None)  # 奇数のときは「休み」を入れる
    n = len(teams)
    created = 0
    for round_no in range(1, n):
        for i in range(n // 2):
            home, away = teams[i], teams[n - 1 - i]
            if home is None or away is None:
                continue
            # 毎節ホームとアウェイを入れ替えて偏りを減らす
            if round_no % 2 == 0:
                home, away = away, home
            Match.objects.create(
                competition=competition,
                round=round_no,
                home_team=home,
                away_team=away,
                bracket_position=i,
            )
            created += 1
        teams = [teams[0], teams[-1], *teams[1:-1]]
    return created


# ------------------------------------------------------------------
# トーナメント
# ------------------------------------------------------------------
def _seed_order(size):
    """シード順の並び。例：size=8 → [1, 8, 4, 5, 2, 7, 3, 6]"""
    order = [1]
    while len(order) < size:
        total = len(order) * 2 + 1
        order = [x for seed in order for x in (seed, total - seed)]
    return order


@transaction.atomic
def generate_bracket(competition):
    """参加チームからトーナメント表を作る。

    チーム数が2の累乗でないときは、上位シードが不戦勝（シード）になる。
    """
    entries = list(competition.entries.select_related("team"))
    if len(entries) < 2:
        raise ValueError("参加チームが2チーム以上必要です。")
    if competition.matches.exists():
        raise ValueError("すでに試合があります。作り直すには試合をリセットしてください。")

    # シード番号が小さい順、未設定は後ろ（名前順）
    entries.sort(key=lambda e: (e.seed is None, e.seed or 0, e.team.name))
    teams_by_seed = {i + 1: e.team for i, e in enumerate(entries)}

    size = 1
    while size < len(entries):
        size *= 2
    rounds = size.bit_length() - 1

    # 決勝から順に作り、各試合に「次の試合」を結び付ける
    matches_by_round = {}
    for round_no in range(rounds, 0, -1):
        count = size // (2 ** round_no)
        matches_by_round[round_no] = []
        for pos in range(count):
            next_match = None
            next_slot = ""
            if round_no < rounds:
                next_match = matches_by_round[round_no + 1][pos // 2]
                next_slot = Match.Slot.HOME if pos % 2 == 0 else Match.Slot.AWAY
            matches_by_round[round_no].append(
                Match.objects.create(
                    competition=competition,
                    round=round_no,
                    bracket_position=pos,
                    next_match=next_match,
                    next_slot=next_slot,
                )
            )

    # 1回戦にチームを入れる。相手がいない（不戦勝）なら次の試合へ進める
    order = _seed_order(size)
    for pos, match in enumerate(matches_by_round[1]):
        home = teams_by_seed.get(order[pos * 2])
        away = teams_by_seed.get(order[pos * 2 + 1])
        if home and away:
            match.home_team, match.away_team = home, away
            match.save()
        else:
            _place_team(match.next_match, match.next_slot, home or away)
            match.delete()
    return competition.matches.count()


def _place_team(match, slot, team):
    if match is None:
        return
    if slot == Match.Slot.HOME:
        match.home_team = team
    else:
        match.away_team = team
    match.save()


def advance_winner(match):
    """トーナメントの試合結果を保存した後、勝者を次の試合に入れる。"""
    if match.competition.format != Competition.Format.TOURNAMENT:
        return
    if match.next_match_id:
        _place_team(match.next_match, match.next_slot, match.winner)


@transaction.atomic
def reset_matches(competition):
    competition.matches.all().delete()


# ------------------------------------------------------------------
# 戦績
# ------------------------------------------------------------------
@dataclass
class Record:
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0

    @property
    def goal_diff(self):
        return self.goals_for - self.goals_against

    @property
    def win_rate(self):
        """勝率（引き分けを除く）。試合がなければ None"""
        decided = self.won + self.lost
        return None if decided == 0 else round(self.won / decided * 100, 1)

    def add(self, scored, conceded):
        self.played += 1
        self.goals_for += scored
        self.goals_against += conceded
        if scored > conceded:
            self.won += 1
        elif scored == conceded:
            self.drawn += 1
        else:
            self.lost += 1


def team_record(team):
    """チームの通算戦績・大会別戦績・試合履歴を返す"""
    from django.db.models import Q

    matches = (
        Match.objects.filter(status=Match.Status.FINISHED)
        .filter(Q(home_team=team) | Q(away_team=team))
        .select_related("competition", "home_team", "away_team")
        .order_by("-played_at", "-id")
    )
    total = Record()
    by_competition = {}
    history = []
    for match in matches:
        is_home = match.home_team_id == team.pk
        scored = match.home_score if is_home else match.away_score
        conceded = match.away_score if is_home else match.home_score
        total.add(scored, conceded)
        by_competition.setdefault(match.competition, Record()).add(scored, conceded)
        result = "勝" if scored > conceded else ("分" if scored == conceded else "負")
        history.append(
            {
                "match": match,
                "opponent": match.away_team if is_home else match.home_team,
                "scored": scored,
                "conceded": conceded,
                "result": result,
            }
        )
    return {
        "total": total,
        "by_competition": list(by_competition.items()),
        "history": history,
    }
