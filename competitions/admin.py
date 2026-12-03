from django.contrib import admin

from .models import Competition, Entry, Match, PlayerStat


class EntryInline(admin.TabularInline):
    model = Entry
    extra = 0


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    list_display = ["name", "format", "start_date", "end_date"]
    inlines = [EntryInline]


class PlayerStatInline(admin.TabularInline):
    model = PlayerStat
    extra = 0


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ["__str__", "competition", "home_score", "away_score", "status"]
    list_filter = ["competition", "status"]
    inlines = [PlayerStatInline]
