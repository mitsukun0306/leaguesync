from django import forms

from .models import Player, Team


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name", "short_name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class PlayerForm(forms.ModelForm):
    class Meta:
        model = Player
        fields = ["name", "team", "number", "position"]
