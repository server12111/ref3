from aiogram import Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from handlers.button_helper import answer_with_content
from keyboards.main import main_menu_kb

router = Router()


@router.callback_query(lambda c: c.data == "sponsors:check")
async def cb_sponsors_check(callback: CallbackQuery, session: AsyncSession) -> None:
    """
    Called when the user presses "✅ Подтвердить" on the sponsor wall.

    FlyerMiddleware already verified that all subscriptions are confirmed
    before this handler runs. We open the main menu.
    """
    default_text = (
        "👋 <b>Главное меню</b>\n\n"
        "🌟 Зарабатывай Telegram Stars прямо здесь:\n\n"
        "• ⭐ <b>Рефералы</b> — приглашай друзей и получай звёзды за каждого\n"
        "• 📋 <b>Задания</b> — подписывайся на каналы и выполняй задачи\n"
        "• 🎮 <b>Игры</b> — испытай удачу в мини-играх\n"
        "• 🎁 <b>Бонус</b> — бесплатные звёзды каждые 24 часа\n"
        "• 💰 <b>Вывод</b> — выводи накопленное на свой Telegram\n\n"
        "Выбери раздел ниже 👇"
    )
    await answer_with_content(callback, session, "menu:main", default_text, main_menu_kb())
    await callback.answer("✅ Подписка подтверждена!")
