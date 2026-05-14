from __future__ import annotations

import pytest


@pytest.fixture
def bot_token() -> str:
    # Public Telegram test-bot token — safe to commit; matches docs examples.
    return "5768337691:AAH5YkoiEuPk8-FZa32hStHTqXiLPtAEhx8"


@pytest.fixture
def sample_user() -> dict[str, str | int | bool]:
    return {
        "id": 12345,
        "first_name": "Ali",
        "last_name": "Tester",
        "username": "ali_tester",
        "language_code": "ru",
        "is_premium": False,
    }
