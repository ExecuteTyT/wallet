from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from bot.config import get_settings

router = Router()


def _open_app_keyboard(url: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Открыть Hisab", web_app=WebAppInfo(url=url))],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    settings = get_settings()
    name = message.from_user.first_name if message.from_user else "друг"
    text = (
        f"Привет, <b>{name}</b>! 👋\n\n"
        "Hisab — личный финансовый учёт прямо в Telegram.\n"
        "Нажми кнопку ниже, чтобы открыть приложение."
    )
    await message.answer(text, reply_markup=_open_app_keyboard(settings.miniapp_url))


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    text = (
        "<b>Команды бота</b>\n"
        "/start — открыть приложение\n"
        "/help — эта справка\n\n"
        "Все операции (доходы, расходы, цели, аналитика) — внутри Mini App."
    )
    await message.answer(text)


@router.message(F.web_app_data)
async def web_app_data(message: Message) -> None:
    # Reserved for future use: data the WebApp sends back via `sendData`.
    await message.answer("Получены данные из Mini App.")


async def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
