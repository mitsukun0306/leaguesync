from django.contrib.auth import get_user_model
from django.test import TestCase


class LoggedInTestCase(TestCase):
    """運営者としてログインした状態でテストする"""

    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_user("admin", password="pass")
        self.client.force_login(self.user)
