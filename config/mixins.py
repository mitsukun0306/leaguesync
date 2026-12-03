class ModelNameMixin:
    """共通テンプレート（form.html / confirm_delete.html）でモデル名を表示するため"""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["model_name"] = self.model._meta.verbose_name
        return context
