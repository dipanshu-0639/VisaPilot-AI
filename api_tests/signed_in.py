"""Scoped dependency override only for existing functional tests."""
from unittest.mock import patch
from uuid import UUID
from backend.api.auth import Account, current_user
from backend.api.main import app


class SignedIn:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        account = Account(id=UUID(int=1), email="demo@example.com")
        cls.enterClassContext(patch.dict(app.dependency_overrides, {current_user: lambda: account}))
