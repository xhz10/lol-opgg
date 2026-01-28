"""Configuration and constants for lol-opgg skill."""

from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"
CHAMPIONS_FILE = DATA_DIR / "champions.json"

# Cache settings
CACHE_TTL = 3600  # 1 hour in seconds

# OP.GG URLs
OPGG_BASE_URL = "https://www.op.gg"
OPGG_CHAMPION_URL = f"{OPGG_BASE_URL}/champions"
OPGG_CN_BASE_URL = "https://op.gg"
OPGG_CN_CHAMPION_URL = f"{OPGG_CN_BASE_URL}/{{region}}/lol/champions"

# Tier mappings (Chinese -> English)
TIER_MAPPING = {
    "黑铁": "iron",
    "青铜": "bronze",
    "白银": "silver",
    "黄金": "gold",
    "黄金+": "gold_plus",
    "铂金": "platinum",
    "铂金+": "platinum_plus",
    "翡翠": "emerald",
    "翡翠+": "emerald_plus",
    "钻石": "diamond",
    "钻石+": "diamond_plus",
    "大师": "master",
    "大师+": "master_plus",
    "宗师": "grandmaster",
    "王者": "challenger",
    "全部": "all",
    "默认": "platinum_plus",
}

# Default tier if not specified
DEFAULT_TIER = "platinum_plus"

# Request settings
REQUEST_TIMEOUT = 10
REQUEST_DELAY = 1.5  # seconds between requests

# User-Agent to avoid blocking
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
