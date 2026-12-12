"""Settings for the Donchian 20/10 bot.

Secrets come only from the environment (normally loaded from `.env`).
Every numeric safety setting is validated here, and the hard limits are
enforced again in `portfolio.py` and `execution.py` so a bad config value
can never widen them.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

SECTOR_ETFS = ("XLK", "XLF", "XLV", "XLY", "XLP", "XLE", "XLI", "XLB", "XLU", "XLRE", "XLC")
# GDX (gold miners), SIL (silver miners), SOXL (3x leveraged semiconductors).
# Bearish exposure without shorting: buy inverse ETFs (still long only, no borrowing).
# Each one maps to the fund it mirrors; the bot never holds both sides of a pair.
# All are tradable and fractionable on Webull (checked Dec 2026). Factors: SOXS -3x, others -2x.
INVERSE_PAIRS = {
    "SOXS": "SOXL",   # Direxion Semiconductor Bear 3X
    "DUST": "GDX",    # Direxion Gold Miners Bear 2X
    "ERY": "XLE",     # Direxion Energy Bear 2X
    "SKF": "XLF",     # ProShares UltraShort Financials
    "REW": "XLK",     # ProShares UltraShort Technology
}
DEFAULT_UNIVERSE = SECTOR_ETFS + ("GDX", "SIL", "SOXL") + tuple(INVERSE_PAIRS)

# Hosts from https://developer.webull.com/apis/llms.txt ("Base URLs").
HOSTS = {
    "production": "api.webull.com",
    "sandbox": "api.sandbox.webull.com",
}

# The only account class this bot may ever trade
# (account_class enum in /trading/accounts/list).
REQUIRED_ACCOUNT_CLASS = "INDIVIDUAL_MARGIN"

# Broker rule (Trading API > Stocks > Fractional Shares): fractional orders
# must be MARKET, quantity in (0, 1], and order value at least $5.
BROKER_FRACTIONAL_MIN_USD = 5.0

# client_order_id: "Maximum length is 32 characters and must be unique per account."
CLIENT_ORDER_ID_MAX_LEN = 32


class ConfigError(RuntimeError):
    pass


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError as e:
        raise ConfigError(f"{name} must be a number") from e


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as e:
        raise ConfigError(f"{name} must be an integer") from e


@dataclass
class Settings:
    # Strategy
    universe: tuple[str, ...] = DEFAULT_UNIVERSE
    pairs: dict = field(default_factory=lambda: dict(INVERSE_PAIRS))  # fund -> opposite fund
    entry_lookback: int = 20
    exit_lookback: int = 10
    atr_period: int = 20
    max_positions: int = 5

    # Money limits
    per_order_cap_usd: float = 50.0
    max_invested_pct: float = 1.0          # of equity; can never exceed 1.0 (no margin)
    min_order_usd: float = BROKER_FRACTIONAL_MIN_USD

    # Orders
    buy_limit_offset: float = 0.003        # marketable limit for whole-share legs: ask * (1 + x)
    sell_limit_offset: float = 0.003       # bid * (1 - x)
    cancel_after_minutes: int = 30         # cancel anything unfilled at open + N minutes
    submit_window_minutes: int = 25        # refuse to submit later than open + N minutes
    poll_seconds: int = 15
    fractional_buy_entrust: str = "AMOUNT"  # AMOUNT (by dollars) or QTY

    # Backtest
    backtest_start: str = "2022-05-02"
    backtest_initial_cash: float = 100.0
    backtest_slippage: float = 0.0005      # 0.05% per side

    # Paths
    project_dir: Path = PROJECT_DIR
    data_dir: Path = field(default_factory=lambda: PROJECT_DIR / "data" / "bars")
    log_dir: Path = field(default_factory=lambda: PROJECT_DIR / "logs")
    state_dir: Path = field(default_factory=lambda: PROJECT_DIR / "state")
    token_dir: Path = field(default_factory=lambda: PROJECT_DIR / "conf")

    # Notifications (off by default)
    notify_enabled: bool = False
    notify_webhook_url: str = ""
    notify_telegram_chat_id: str = ""

    def validate(self) -> "Settings":
        if not self.universe:
            raise ConfigError("universe is empty")
        if self.max_positions < 1:
            raise ConfigError("max_positions must be >= 1")
        if self.per_order_cap_usd <= 0:
            raise ConfigError("per_order_cap_usd must be > 0")
        if not (0 < self.max_invested_pct <= 1.0):
            raise ConfigError("max_invested_pct must be in (0, 1]; above 1 would mean borrowing")
        if self.min_order_usd < BROKER_FRACTIONAL_MIN_USD:
            raise ConfigError(f"min_order_usd cannot be below the broker minimum ${BROKER_FRACTIONAL_MIN_USD}")
        if not (0 <= self.buy_limit_offset <= 0.02 and 0 <= self.sell_limit_offset <= 0.02):
            raise ConfigError("limit offsets must be between 0 and 2%")
        if self.fractional_buy_entrust not in ("AMOUNT", "QTY"):
            raise ConfigError("fractional_buy_entrust must be AMOUNT or QTY")
        if self.entry_lookback < 2 or self.exit_lookback < 2 or self.atr_period < 2:
            raise ConfigError("lookbacks must be >= 2")
        return self

    @property
    def kill_file(self) -> Path:
        return self.project_dir / "KILL"


# Paper (sandbox) accounts are funded separately (e.g. $100k), so paper mode has its own per-order cap.
DEFAULT_PAPER_PER_ORDER_CAP_USD = 25_000.0


def load_settings(env_file: Path | None = None, mode: str | None = None) -> Settings:
    """Load `.env` (if present) and build validated settings.
    In paper mode BOT_PAPER_PER_ORDER_CAP_USD replaces the live per-order cap."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover
        load_dotenv = None
    if load_dotenv is not None:
        load_dotenv(env_file or PROJECT_DIR / ".env", override=False)

    s = Settings()
    universe = os.environ.get("BOT_UNIVERSE", "").strip()
    if universe:
        s.universe = tuple(x.strip().upper() for x in universe.split(",") if x.strip())
        s.pairs = {k: v for k, v in s.pairs.items() if k in s.universe and v in s.universe}
    s.max_positions = _env_int("BOT_MAX_POSITIONS", s.max_positions)
    s.per_order_cap_usd = _env_float("BOT_PER_ORDER_CAP_USD", s.per_order_cap_usd)
    if mode == "paper":
        s.per_order_cap_usd = _env_float("BOT_PAPER_PER_ORDER_CAP_USD", DEFAULT_PAPER_PER_ORDER_CAP_USD)
    s.max_invested_pct = _env_float("BOT_MAX_INVESTED_PCT", s.max_invested_pct)
    s.min_order_usd = _env_float("BOT_MIN_ORDER_USD", s.min_order_usd)
    s.buy_limit_offset = _env_float("BOT_BUY_LIMIT_OFFSET", s.buy_limit_offset)
    s.sell_limit_offset = _env_float("BOT_SELL_LIMIT_OFFSET", s.sell_limit_offset)
    s.cancel_after_minutes = _env_int("BOT_CANCEL_AFTER_MINUTES", s.cancel_after_minutes)
    s.submit_window_minutes = _env_int("BOT_SUBMIT_WINDOW_MINUTES", s.submit_window_minutes)
    s.fractional_buy_entrust = os.environ.get("BOT_FRACTIONAL_BUY_ENTRUST", s.fractional_buy_entrust).upper()
    s.notify_enabled = os.environ.get("NOTIFY_ENABLED", "0") == "1"
    s.notify_webhook_url = os.environ.get("NOTIFY_WEBHOOK_URL", "")
    s.notify_telegram_chat_id = os.environ.get("NOTIFY_TELEGRAM_CHAT_ID", "")
    return s.validate()


@dataclass(frozen=True)
class Credentials:
    app_key: str
    app_secret: str
    account_id: str
    env: str  # "production" or "sandbox"

    def __repr__(self) -> str:  # never print secrets
        return f"Credentials(env={self.env!r}, app_key=***, app_secret=***, account_id=***{self.account_id[-4:]})"

    __str__ = __repr__


def load_credentials(env: str, require_account: bool = True) -> Credentials:
    """Production uses WEBULL_*; the sandbox uses WEBULL_SANDBOX_* (separate keys and accounts)."""
    if env not in HOSTS:
        raise ConfigError(f"unknown environment {env!r}")
    prefix = "WEBULL_" if env == "production" else "WEBULL_SANDBOX_"
    key = os.environ.get(prefix + "APP_KEY", "").strip()
    secret = os.environ.get(prefix + "APP_SECRET", "").strip()
    account = os.environ.get(prefix + "ACCOUNT_ID", "").strip()
    if not key or not secret:
        raise ConfigError(f"{prefix}APP_KEY and {prefix}APP_SECRET must be set in .env")
    if require_account and not account:
        raise ConfigError(f"{prefix}ACCOUNT_ID is not set: refusing to run")
    return Credentials(key, secret, account, env)


def secret_values() -> list[str]:
    """Values the log redaction filter must never let through."""
    names = ["WEBULL_APP_KEY", "WEBULL_APP_SECRET", "WEBULL_SANDBOX_APP_KEY", "WEBULL_SANDBOX_APP_SECRET",
             "NOTIFY_WEBHOOK_URL"]
    return [v for v in (os.environ.get(n, "") for n in names) if len(v) >= 6]
