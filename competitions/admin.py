from django.contrib import admin

from .models import Competition, Entry


class EntryInline(admin.TabularInline):
    model = Entry
    extra = 0


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    list_display = ["name", "format", "start_date", "end_date"]
    inlines = [EntryInline]
