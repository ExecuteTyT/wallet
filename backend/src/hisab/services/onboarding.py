"""First-login bootstrap: seed default projects, categories, and accounts."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hisab.models import Account, Category, Project, User
from hisab.models.enums import AccountSubtype, AccountType

DEFAULT_PROJECTS: list[tuple[str, str, str, str]] = [
    ("braid", "Braid VPN", "#0ea5e9", "🔒"),
    ("makon", "MAKON", "#f59e0b", "🏭"),
    ("fastener", "Крепёж", "#84cc16", "🔩"),
    ("neomax", "NEOMAX кабели", "#a855f7", "🔌"),
    ("freelance", "Фриланс", "#ef4444", "💻"),
]

DEFAULT_EXPENSE_CATEGORIES: list[str] = [
    "Продукты",
    "Кафе и рестораны",
    "Транспорт",
    "Жильё (аренда/ипотека)",
    "Коммуналка",
    "Связь и интернет",
    "Подписки",
    "Здоровье",
    "Одежда",
    "Развлечения",
    "Подарки",
    "Образование",
    "Авто",
    "Командировки",
    "Хобби",
    "Прочее",
]

DEFAULT_INCOME_CATEGORIES: list[str] = [
    "Зарплата/гонорар",
    "Возврат долга",
    "Подарок",
    "Прочее",
]


async def has_been_bootstrapped(session: AsyncSession, user_id) -> bool:
    stmt = select(Project.id).where(Project.user_id == user_id).limit(1)
    res = await session.scalar(stmt)
    return res is not None


async def bootstrap_user(session: AsyncSession, user: User) -> None:
    """Seed default projects/categories/accounts for a freshly-created user.

    Idempotent: returns silently if any project already exists.
    """
    if await has_been_bootstrapped(session, user.id):
        return

    for code, name, color, icon in DEFAULT_PROJECTS:
        session.add(
            Project(
                user_id=user.id,
                code=code,
                name=name,
                color=color,
                icon=icon,
            )
        )

    for idx, name in enumerate(DEFAULT_EXPENSE_CATEGORIES):
        session.add(
            Category(
                user_id=user.id,
                name=name,
                kind=AccountType.expense.value,
                sort_order=idx,
            )
        )
    for idx, name in enumerate(DEFAULT_INCOME_CATEGORIES):
        session.add(
            Category(
                user_id=user.id,
                name=name,
                kind=AccountType.income.value,
                sort_order=idx,
            )
        )

    session.add(
        Account(
            user_id=user.id,
            name="ПСБ карта",
            type=AccountType.asset.value,
            subtype=AccountSubtype.card.value,
        )
    )
    session.add(
        Account(
            user_id=user.id,
            name="Заначка",
            type=AccountType.asset.value,
            subtype=AccountSubtype.cash.value,
            sort_order=1,
        )
    )

    await session.flush()
