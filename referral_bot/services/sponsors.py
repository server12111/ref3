import logging

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def get_active_sponsors(session: AsyncSession) -> list:
    from database.models import Sponsor
    result = await session.execute(select(Sponsor).where(Sponsor.is_active == True))
    return result.scalars().all()


async def check_sponsors_subscription(
    bot: Bot,
    user_id: int,
    sponsors: list,
    session: AsyncSession,
) -> list:
    """Return list of sponsors the user is NOT subscribed to.

    If the bot cannot access a channel (removed/kicked), that sponsor is
    automatically deactivated so it no longer blocks users.
    """
    not_subscribed = []
    for sponsor in sponsors:
        try:
            member = await bot.get_chat_member(chat_id=sponsor.channel_id, user_id=user_id)
            if member.status not in ("member", "administrator", "creator"):
                not_subscribed.append(sponsor)
        except Exception as exc:
            logger.warning(
                "get_chat_member failed for sponsor channel=%s user=%s: %s",
                sponsor.channel_id, user_id, exc,
            )
            # Bot was likely removed from the channel — deactivate it
            sponsor.is_active = False
            await session.commit()
    return not_subscribed


def build_sponsor_wall_kb(sponsors: list) -> InlineKeyboardMarkup:
    """Build the inline keyboard shown to users who are not subscribed."""
    builder = InlineKeyboardBuilder()
    for sponsor in sponsors:
        if sponsor.url:
            url = sponsor.url
        elif sponsor.channel_id.startswith("@"):
            url = f"https://t.me/{sponsor.channel_id[1:]}"
        else:
            url = f"https://t.me/c/{sponsor.channel_id.lstrip('-').replace('100', '', 1)}"
        builder.row(InlineKeyboardButton(text=sponsor.button_text, url=url))
    builder.row(InlineKeyboardButton(text="✅ Подтвердить", callback_data="sponsors:check"))
    return builder.as_markup()
