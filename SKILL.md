---
name: lol-opgg
description: OP.GG LoL data skill for champion build recommendations
---

# OP.GG LoL Data Skill

Scrape League of Legends champion data from op.gg including items, runes, counters, skill orders, and summoner spells.

## Usage

Query champion data using natural Chinese or English:

```
"薇恩黄金分段出什么"
"vayne platinum_plus runes"
"ezreal counters in diamond"
"薇恩符文配置"
"ez怎么打亚索"
```

## Triggers

The skill activates on queries containing:
- Champion names (Chinese or English)
- Tier indicators (黄金, 铂金, 钻石, etc.)
- Data type requests (出什么, 符文, counters, etc.)
- Matchup mentions (vs, 面对, 对线)

## Implementation

Use the Python scripts in `scripts/`:

1. **run.py** - Universal runner with venv management
2. **champion_mapper.py** - Chinese/English name conversion
3. **opgg_playwright_scraper.py** - **Primary**: Playwright browser automation (bypasses CloudFront)
4. **opgg_scraper.py** - Multi-method fallback (API → Fallback)
5. **opgg_html_scraper.py** - HTML parser for Chinese site
6. **cache_manager.py** - 1-hour cache

### Example Workflow

```python
from scripts.run import run_script

# Map Chinese name
run_script('champion_mapper.py', '--name', '薇恩')
# Output: vayne

# Fetch champion data (requires system Python with Playwright)
python3 scripts/opgg_playwright_scraper.py --champion vayne --tier platinum_plus
```

### Data Sources

The scraper tries multiple methods in order:
1. **Playwright** - Real browser automation (bypasses CloudFront protection) ⭐
2. **Internal API** - Fast JSON endpoint (if available)
3. **Fallback** - Returns placeholder data with op.gg URL

### Playwright Integration

**Requirements:**
- `pip3 install playwright`
- `python3 -m playwright install chromium`

**Usage:**
```bash
# Direct usage (recommended)
python3 scripts/opgg_playwright_scraper.py --champion vayne --tier platinum_plus

# With cache bypass
python3 scripts/opgg_playwright_scraper.py --champion vayne --tier gold --no-cache

# JSON output
python3 scripts/opgg_playwright_scraper.py --champion vayne --format json
```

**Note:** Playwright runs with `headless=False` (visible browser) to bypass CloudFront detection. The browser window will open briefly during scraping.

### URL Format

The scraper uses the Chinese site URL:
```
https://op.gg/zh-cn/lol/champions/{champion}/build?tier={tier}&type=ranked
```

Where:
- `{champion}`: English champion name (e.g., vayne, jayce, varus)
- `{tier}`: Rank tier (e.g., gold, platinum_plus, diamond_plus)

## Tier Mapping

| Chinese | English (op.gg) |
|---------|-----------------|
| 黄金 | gold |
| 铂金 | platinum_plus |
| 钻石 | diamond_plus |
| 翡翠 | emerald_plus |
| 大师 | master_plus |

## Output Format

Returns JSON with:
- `items`: Starter, boots, core builds with pick/win rates
- `runes`: Primary/secondary paths, keystones
- `counters`: Weak/strong against with win rates
- `skills`: Skill order recommendations
- `summoner_spells`: Most common spell combos

## Query Patterns

| Pattern | Example |
|---------|---------|
| `{champion} {tier} 出什么` | "薇恩铂金出什么" |
| `{champion} 符文` | "薇恩符文" |
| `{champion} vs {opponent}` | "vayne vs ezreal" |
| `{champion} {tier}` | "ez diamond" |
| `{champion} 天敌` | "薇恩天敌" |

## Notes

- Cache expires after 1 hour
- Playwright requires visible browser window (`headless=False`) to bypass CloudFront
- Counter data may be limited in text-only parsing (champion names might be in images)
- Each query takes ~10-15 seconds due to browser automation
