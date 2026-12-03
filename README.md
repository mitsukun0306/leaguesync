# LeagueSync

ゲーム・スポーツの「リーグ戦・大会運営＆戦績データベース」。Python / Django で作る学校課題のオリジナルアプリです。

- 設計書：[docs/design.md](docs/design.md)

## 動かし方（ローカル）

Python 3.11 以上が必要です。

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate

# Windows PowerShell
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 共通
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # 管理画面を使う場合
python manage.py runserver
```

ブラウザで http://127.0.0.1:8000/ を開きます。

## テスト

```bash
python manage.py test
```

## 進み具合

- [x] ステップ1：設計書
- [x] ステップ2：チーム・選手・大会の登録／一覧／詳細／編集／削除、参加チームの登録
- [x] ステップ3：試合結果入力、順位表の自動計算、総当たり日程の自動作成、トーナメント表と勝ち上がり
- [ ] ステップ4：戦績・ログイン・テスト
