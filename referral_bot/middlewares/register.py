from typing import Callable, Awaitable, Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery

from database.engine import SessionFactory
from config import config


class SessionMiddleware(BaseMiddleware):
    """Injects async DB session into every handler."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with SessionFactory() as session:
            data["session"] = session
            return await handler(event, data)


class FlyerMiddleware(BaseMiddleware):
    """
    Enforces subscription check before any bot feature.

    Two modes (stored in BotSettings key "subscription_mode"):
      - "subgram"  (default) — delegates to Flyer API
      - "standard"           — checks local sponsors via getChatMember

    /admin and /start are always whitelisted:
      • /admin  — admin panel, never blocked
      • /start  — registration runs first; the start handler itself shows the
                  subscription wall when in standard mode, preventing a loop.
    Admins always bypass the check entirely.
    """

    _SKIP_COMMANDS = {"/admin", "/start"}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        from services.flyer import check_subscription

        if isinstance(event, Message):
            user = event.from_user
            text = event.text or ""
            if any(text.startswith(cmd) for cmd in self._SKIP_COMMANDS):
                return await handler(event, data)

        elif isinstance(event, CallbackQuery):
            user = event.from_user

        else:
            return await handler(event, data)

        if user is None:
            return await handler(event, data)

        # Admins always bypass
        if user.id in config.ADMIN_IDS:
            return await handler(event, data)

        # ── Determine active mode ──────────────────────────────────────────
        session = data.get("session")
        mode = "subgram"
        if session:
            from database.models import BotSettings
            mode_row = await session.get(BotSettings, "subscription_mode")
            if mode_row:
                mode = mode_row.value

        # ── Subgram mode ───────────────────────────────────────────────────
        if mode == "subgram":
            subscribed = await check_subscription(
                user_id=user.id,
                language_code=user.language_code,
            )
            if not subscribed:
                # Flyer already sent the subscription wall automatically.
                if isinstance(event, CallbackQuery):
                    try:
                        await event.answer()
                    except Exception:
                        pass
                return  # block

        # ── Standard mode ──────────────────────────────────────────────────
        else:
            if session:
                from services.sponsors import (
                    get_active_sponsors,
                    check_sponsors_subscription,
                    build_sponsor_wall_kb,
                )
                sponsors = await get_active_sponsors(session)

                if sponsors:
                    bot = data.get("bot") or getattr(event, "bot", None)
                    if bot:
                        not_subscribed = await check_sponsors_subscription(
                            bot, user.id, sponsors, session
                        )

                        if not_subscribed:
                            wall_text = (
                                "📢 <b>Подпишитесь на каналы ниже и нажмите «Подтвердить».</b>"
                            )
                            wall_kb = build_sponsor_wall_kb(sponsors)

                            if isinstance(event, CallbackQuery):
                                if event.data == "sponsors:check":
                                    # User pressed Confirm but is still not subscribed
                                    await event.answer(
                                        "❌ Вы не подписались на все каналы.\n"
                                        "Подпишитесь и нажмите «Подтвердить».",
                                        show_alert=True,
                                    )
                                else:
                                    try:
                                        await event.answer()
                                    except Exception:
                                        pass
                                    await event.message.answer(wall_text, reply_markup=wall_kb)
                            else:
                                await event.answer(wall_text, reply_markup=wall_kb)
                            return  # block

        return await handler(event, data)


class RegisteredUserMiddleware(BaseMiddleware):
    """
    Blocks unregistered users from using the bot without /start.
    Admins always bypass this check.
    """

    SKIP_TEXT = {"/start", "/admin"}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        from database.models import User

        user = None
        if isinstance(event, Message):
            user = event.from_user
        elif isinstance(event, CallbackQuery):
            user = event.from_user
        else:
            return await handler(event, data)

        if user is None:
            return

        # Admins: try to load db_user; if not registered yet — require /start first
        if user.id in config.ADMIN_IDS:
            session = data.get("session")
            db_user = None
            if session:
                db_user = await session.get(User, user.id)
            if db_user:
                data["db_user"] = db_user
                return await handler(event, data)
            # Admin not in DB yet — allow /start and /admin, block the rest
            if isinstance(event, Message):
                text = event.text or ""
                if any(text.startswith(cmd) for cmd in {"/start", "/admin"}):
                    return await handler(event, data)
                await event.answer("Нажми /start чтобы начать.")
            elif isinstance(event, CallbackQuery):
                await event.answer("Сначала нажми /start.", show_alert=True)
            return

        # Skip /start and /admin for regular users too
        if isinstance(event, Message):
            text = event.text or ""
            if any(text.startswith(cmd) for cmd in self.SKIP_TEXT):
                return await handler(event, data)

        # Allow sponsors:check so the user can open the main menu
        # after confirming subscription (FlyerMiddleware already verified subscriptions)
        if isinstance(event, CallbackQuery) and event.data == "sponsors:check":
            session = data.get("session")
            if session:
                db_user = await session.get(User, user.id)
                if db_user:
                    data["db_user"] = db_user
            return await handler(event, data)

        session = data.get("session")
        if session is None:
            return

        db_user = await session.get(User, user.id)
        if db_user is None:
            if isinstance(event, Message):
                await event.answer("Нажми /start чтобы начать.")
            elif isinstance(event, CallbackQuery):
                await event.answer("Сначала нажми /start.", show_alert=True)
            return

        data["db_user"] = db_user
        return await handler(event, data)
