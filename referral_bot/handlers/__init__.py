from handlers import start, earn, bonus, profile, promo, withdraw, tasks, top, games, admin, sponsors

routers = [
    sponsors.router,  # must be before start so sponsors:check is matched first
    start.router,
    earn.router,
    bonus.router,
    profile.router,
    promo.router,
    withdraw.router,
    tasks.router,
    top.router,
    games.router,
    admin.router,
]

__all__ = ["routers"]
