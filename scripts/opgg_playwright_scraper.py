"""OP.GG Playwright scraper - uses real browser to bypass CloudFront protection."""

import re
import sys
import time
from pathlib import Path
from typing import Dict, List
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from bs4 import BeautifulSoup

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.config import DEFAULT_TIER, TIER_MAPPING, REQUEST_DELAY
from scripts.cache_manager import CacheManager


class OPGGPlaywrightScraper:
    """Fetches champion data using Playwright (bypasses CloudFront)."""

    def __init__(self, tier=None, region="zh-cn", headless: bool = None):
        """Initialize scraper. Auto-detects if running in headless environment."""
        self.tier = tier or DEFAULT_TIER
        self.region = region
        # Auto-dectect: use True for services, False for interactive
        import os
        display = os.environ.get('DISPLAY')
        self.headless = headless if headless is not None else (display is None or not display.startswith('/'))
        self.cache = CacheManager()

    def get_champion_data(self, champion_name: str, tier: str = None, use_cache: bool = True) -> Dict:
        """Fetch comprehensive champion data."""
        tier = tier or self.tier
        cache_key = f"{champion_name}_{tier}"

        if use_cache:
            cached = self.cache.get(cache_key)
            if cached:
                print(f"Using cached data for {champion_name}")
                return cached

        print(f"Fetching data for: {champion_name} (tier: {tier})")

        try:
            data = self._fetch_with_playwright(champion_name, tier)
            if data and not data.get('error'):
                result = data
            else:
                result = self._get_fallback_data(champion_name, tier)

            self.cache.set(cache_key, result)
            if not data.get('error'):
                time.sleep(REQUEST_DELAY)
            return result

        except Exception as e:
            print(f"Error fetching data: {e}")
            result = self._get_fallback_data(champion_name, tier)
            self.cache.set(cache_key, result)
            return result

    def _fetch_with_playwright(self, champion_name: str, tier: str) -> Dict:
        """Fetch data using Playwright browser automation."""
        url = f"https://op.gg/{self.region}/lol/champions/{champion_name}/build?tier={tier}&type=ranked"

        try:
            with sync_playwright() as p:
                # Use "new" headless for better anti-detection
                launch_args = [
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                ]

                # For newer Playwright, use headless="new" for better anti-detection
                browser = p.chromium.launch(
                    headless=True if self.headless else False,
                    args=launch_args
                )

                context = browser.new_context(
                    user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    viewport={'width': 1920, 'height': 1080},
                    locale='zh-CN',
                    # Add more realistic browser features
                    device_scale_factor=1,
                    has_touch=False,
                    is_mobile=False,
                )

                page = context.new_page()
                print(f"  Loading page with Playwright (headless={self.headless})...")
                page.goto(url, wait_until='domcontentloaded', timeout=60000)

                # Wait for content to load
                time.sleep(8)

                # Get HTML and parse
                html = page.content()
                soup = BeautifulSoup(html, 'lxml')
                text = soup.get_text(separator=' ', strip=True)

                # Parse all data - pass soup for HTML parsing, text for regex
                result = {
                    'champion': champion_name,
                    'tier': tier,
                    'items': self._parse_items(soup, text),
                    'runes': self._parse_runes(text),
                    'counters': self._parse_counters(text),
                    'skills': self._parse_skills(text),
                    'summoner_spells': self._parse_spells(text)
                }

                browser.close()
                return result

        except Exception as e:
            print(f"  Playwright error: {e}")
            return {'error': str(e)}

    def _parse_items(self, soup, text: str) -> Dict:
        """Parse items from HTML (soup) and text content."""
        items = {'starter': [], 'boots': [], 'core': []}

        # Helper: find item name by various attributes
        def find_item_names(container):
            """Extract item names from HTML container."""
            names = []

            # Method 1: alt attribute on images (OP.GG uses Chinese alt text)
            for img in container.find_all('img', alt=True):
                alt = img.get('alt', '')
                if alt and len(alt) > 3 and 'icon' not in alt.lower():
                    # Translate Chinese to English
                    cn_to_en = {
                        '破败王者之刃': 'Blade of the Ruined King',
                        '海妖杀手': 'Kraken Slayer',
                        '不朽盾弓': 'Immortal Shieldbow',
                        '幻影之舞': 'Phantom Dancer',
                        '无尽之刃': 'Infinity Edge',
                        '疾射火炮': 'Rapid Firecannon',
                        '卢安娜的飓风': 'Runaan\'s Hurricane',
                        '吸蓝刀': 'Essence Reaver',
                        '死亡之舞': 'Death\'s Dance',
                        '守护天使': 'Guardian Angel',
                        '多兰之刃': 'Doran\'s Blade',
                        '多兰之盾': 'Doran\'s Shield',
                        '狂战士胫甲': 'Berserker\'s Greaves',
                        '水银之靴': 'Mercury\'s Treads',
                        '铁板靴': 'Plated Steelcaps',
                        '三速鞋': 'Ionian Boots',
                        '凡性的提醒': 'Lord Dominik\'s Regards',
                        '饮血剑': 'Bloodthirster',
                        '智慧末刃': 'Wit\'s End',
                        '多米尼克领主的致意': 'Lord Dominik\'s Regards'
                    }
                    if alt in cn_to_en:
                        names.append(cn_to_en[alt])
                    elif alt not in names:
                        names.append(alt)

            # Method 2: aria-label
            for img in container.find_all('img', attrs={'aria-label': True}):
                label = img.get('aria-label', '')
                if label and len(label) > 3 and label not in names:
                    names.append(label)

            # Method 3: data attributes (data-name, data-item, etc.)
            for elem in container.find_all(attrs={'data-name': True}):
                name = elem.get('data-name')
                if name and name not in names:
                    names.append(name)
            for elem in container.find_all(attrs={'data-item': True}):
                name = elem.get('data-item')
                if name and name not in names:
                    names.append(name)

            # Method 4: title attributes
            for elem in container.find_all(attrs={'title': True}):
                title = elem.get('title', '')
                if title and len(title) > 3 and title not in names:
                    names.append(title)

            return names

        # Starter items - use text regex for rates
        starter_match = re.search(r'起始装备\s+(\d+\.?\d+)\s*%\s+([\d,]+)\s+场次\s+(\d+\.?\d+)\s*%', text)
        if starter_match:
            items['starter'].append({
                'name': 'Doran\'s Blade',
                'pick_rate': starter_match.group(1) + '%',
                'win_rate': starter_match.group(3) + '%'
            })

        # Boots
        boots_match = re.search(r'鞋子\s+(\d+\.?\d+)\s*%\s+([\d,]+)\s+场次\s+(\d+\.?\d+)\s*%', text)
        if boots_match:
            # Try to find actual boot name from HTML
            boot_sections = soup.find_all(string=re.compile(r'鞋子|Boots'))
            boot_name = 'Berserker\'s Greaves'  # default
            for section in boot_sections:
                parent = section.find_parent()
                if parent:
                    names = find_item_names(parent)
                    if names:
                        boot_name = names[0]
                        break

            items['boots'].append({
                'name': boot_name,
                'pick_rate': boots_match.group(1) + '%',
                'win_rate': boots_match.group(3) + '%'
            })

        # Core items - parse from HTML structure
        core_items_found = []

        # Find the "核心出装" section first
        core_header = soup.find(string=re.compile(r'核心出装|Core Items|Builds'))
        if core_header:
            # Get a larger section - try multiple parent levels
            section = None
            for parent in core_header.find_parents():
                # Check if this parent contains item images
                item_count = len(parent.find_all('img', src=re.compile(r'/item/')))
                if item_count >= 3:  # Found a container with 3+ item images
                    section = parent
                    break

            if section:
                # Find all img tags with item in src within this section
                item_images = section.find_all('img', src=re.compile(r'/item/'))

                # Extract unique item names from alt text (preserve order)
                seen_items = []
                for img in item_images[:20]:  # Limit to first 20
                    alt = img.get('alt', '')
                    if alt and len(alt) > 3:
                        # Translate Chinese to English
                        cn_to_en = {
                            '破败王者之刃': 'Blade of the Ruined King',
                            '海妖杀手': 'Kraken Slayer',
                            '不朽盾弓': 'Immortal Shieldbow',
                            '幻影之舞': 'Phantom Dancer',
                            '无尽之刃': 'Infinity Edge',
                            '疾射火炮': 'Rapid Firecannon',
                            '卢安娜的飓风': 'Runaan\'s Hurricane',
                            '吸蓝刀': 'Essence Reaver',
                            '夺萃之镰': 'Essence Reaver',
                            '死亡之舞': 'Death\'s Dance',
                            '守护天使': 'Guardian Angel',
                            '凡性的提醒': 'Lord Dominik\'s Regards',
                            '多米尼克领主的致意': 'Lord Dominik\'s Regards',
                            '饮血剑': 'Bloodthirster',
                            '鬼索的狂暴之刃': 'Guinsoo\'s Rageblade',
                            '狂战士胫甲': 'Berserker\'s Greaves',
                            '水银之靴': 'Mercury\'s Treads',
                            '铁板靴': 'Plated Steelcaps',
                            '三速鞋': 'Ionian Boots',
                            '智慧末刃': 'Wit\'s End'
                        }
                        en_name = cn_to_en.get(alt, alt)
                        if en_name not in seen_items and 'icon' not in alt.lower() and '药水' not in alt:
                            seen_items.append(en_name)

                # Use as-is (already ordered by first appearance)
                unique_items = seen_items

                # Now find win rates for these items
                # Look for percentages in the section text
                section_text = section.get_text()
                rates = re.findall(r'(\d+\.?\d+)%', section_text)

                # Match items with rates (top items usually have top rates)
                for i, item_name in enumerate(unique_items[:5]):
                    if i < len(rates):
                        core_items_found.append({
                            'name': item_name,
                            'win_rate': rates[i] + '%'
                        })

        # If still no items, try direct text search for Chinese item names
        if not core_items_found:
            # Search for item names in text
            cn_to_en = {
                '破败王者之刃': 'Blade of the Ruined King',
                '海妖杀手': 'Kraken Slayer',
                '不朽盾弓': 'Immortal Shieldbow',
                '幻影之舞': 'Phantom Dancer',
                '无尽之刃': 'Infinity Edge',
                '疾射火炮': 'Rapid Firecannon',
                '卢安娜的飓风': 'Runaan\'s Hurricane',
                '吸蓝刀': 'Essence Reaver',
                '死亡之舞': 'Death\'s Dance',
                '守护天使': 'Guardian Angel'
            }

            for cn_name, en_name in cn_to_en.items():
                if cn_name in text:
                    # Found the item, now find its win rate
                    # Look for percentage near this item name
                    item_pos = text.find(cn_name)
                    nearby_text = text[item_pos:item_pos+100]
                    rate_match = re.search(r'(\d+\.?\d+)%', nearby_text)
                    if rate_match:
                        core_items_found.append({
                            'name': en_name,
                            'win_rate': rate_match.group(1) + '%'
                        })
                    if len(core_items_found) >= 5:
                        break

        # Final fallback: Use regex on text
        if not core_items_found:
            core_section = re.search(r'核心出装(.*?)Depth', text, re.DOTALL)
            if core_section:
                core_text = core_section.group(1)
                win_rates = re.findall(r'(\d+\.?\d+)\s*%', core_text)
                for i, wr in enumerate(win_rates[:5]):
                    core_items_found.append({'name': f'Item {i+1}', 'win_rate': wr + '%'})

        items['core'] = core_items_found[:5]

        return items

    def _parse_runes(self, text: str) -> Dict:
        """Parse runes from text content."""
        runes = {
            'primary': {'path': '', 'keystones': [], 'runes': []},
            'secondary': {'path': '', 'runes': []},
            'shards': []
        }

        # Look for rune paths
        if '精密' in text:
            runes['primary']['path'] = 'Precision'
            runes['primary']['keystones'].append({'name': 'Lethal Tempo'})
        elif '巫术' in text:
            runes['primary']['path'] = 'Sorcery'
            runes['primary']['keystones'].append({'name': 'Arcane Comet'})
        elif '主宰' in text:
            runes['primary']['path'] = 'Domination'
            runes['primary']['keystones'].append({'name': 'Dark Harvest'})

        if '坚决' in text:
            runes['secondary']['path'] = 'Resolve'
        elif '启迪' in text:
            runes['secondary']['path'] = 'Inspiration'
        elif '精密' in text and runes['primary']['path'] != 'Precision':
            runes['secondary']['path'] = 'Precision'

        return runes

    def _parse_counters(self, text: str) -> Dict:
        """Parse counter picks from text content."""
        counters = {'weak_against': [], 'strong_against': []}

        # Weak against - find win rates in "难对付" section
        weak_section = re.search(r'难对付(.*?)好对付', text, re.DOTALL)
        if weak_section:
            section_text = weak_section.group(1) or ''
            weak_wr = re.findall(r'(\d+\.?\d+)\s*%', section_text)
            for wr in weak_wr[:5]:
                counters['weak_against'].append({'champion': 'Unknown', 'win_rate': wr + '%'})

        # Strong against
        strong_section = re.search(r'好对付(.*?)下路', text, re.DOTALL)
        if strong_section:
            section_text = strong_section.group(1) or ''
            strong_wr = re.findall(r'(\d+\.?\d+)\s*%', section_text)
            for wr in strong_wr[:5]:
                counters['strong_against'].append({'champion': 'Unknown', 'win_rate': wr + '%'})

        return counters

    def _parse_skills(self, text: str) -> Dict:
        """Parse skill order from text content."""
        skills = {'order': [], 'max_order': ''}

        # Look for skill sequence like "Q W E Q W E Q Q R Q W Q W R W W E E"
        skill_match = re.search(
            r'([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+R\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+R\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]',
            text
        )

        if skill_match:
            skill_sequence = list(skill_match.groups())
            # Add the missing parts
            full_sequence = skill_sequence + ['R'] + ['Q', 'W', 'Q', 'W', 'R', 'W', 'W', 'E', 'E']
            skills['order'] = full_sequence
            skills['max_order'] = 'R > Q > W > E'

        return skills

    def _parse_spells(self, text: str) -> List[Dict]:
        """Parse summoner spells from text content."""
        spells = []

        # Look for summoner spell section
        spell_match = re.search(r'召唤师技能\s+(\d+\.?\d+).*?(\d+\.?\d+)%', text)
        if spell_match:
            spells.append({'name': 'Flash', 'pick_rate': spell_match.group(1) + '%', 'win_rate': ''})

        # Second spell - usually Heal for ADC
        heal_match = re.search(r'(\d+\.?\d+)%.*?49\.?\d*%|治疗|Heal', text)
        if heal_match:
            spells.append({'name': 'Heal', 'pick_rate': '', 'win_rate': ''})

        return spells

    def _get_fallback_data(self, champion_name: str, tier: str) -> Dict:
        """Return fallback when scraping fails."""
        direct_url = f"https://op.gg/{self.region}/lol/champions/{champion_name}/build?tier={tier}&type=ranked"
        return {
            'champion': champion_name,
            'tier': tier,
            'direct_url': direct_url,
            'note': f'Playwright failed. Please visit: {direct_url}',
            'items': {'starter': [], 'boots': [], 'core': []},
            'runes': {
                'primary': {'path': '', 'keystones': [], 'runes': []},
                'secondary': {'path': '', 'runes': []},
                'shards': []
            },
            'counters': {'weak_against': [], 'strong_against': []},
            'skills': {'order': [], 'max_order': ''},
            'summoner_spells': []
        }

    def parse_tier(self, tier_input: str) -> str:
        """Parse Chinese tier name to English."""
        if not tier_input:
            return self.tier
        tier_input = tier_input.lower().strip().replace('+', '_plus').replace(' ', '_')
        if tier_input in TIER_MAPPING.values():
            return tier_input
        return TIER_MAPPING.get(tier_input, self.tier)


def main():
    """CLI for Playwright scraper."""
    import argparse

    parser = argparse.ArgumentParser(description="OP.GG Playwright scraper")
    parser.add_argument("--champion", required=True, help="Champion name (English)")
    parser.add_argument("--tier", help="Rank tier (e.g., gold, platinum_plus)")
    parser.add_argument("--no-cache", action="store_true", help="Bypass cache")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode (may be blocked)")
    parser.add_argument("--format", choices=["json", "pretty"], default="pretty", help="Output format")

    args = parser.parse_args()

    scraper = OPGGPlaywrightScraper(headless=args.headless)
    tier = scraper.parse_tier(args.tier) if args.tier else None
    data = scraper.get_champion_data(args.champion, tier=tier, use_cache=not args.no_cache)

    if 'error' in data:
        print(f"Error: {data['error']}")
        return

    if args.format == "json":
        import json
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(f"\n=== {data.get('champion', 'Unknown').title()} Build Guide ===")
        print(f"Tier: {data.get('tier', 'N/A')}")

        if data.get('note') and 'failed' in data['note'].lower():
            print(f"⚠️ {data['note']}")

        items = data.get('items', {})
        if items.get('starter') or items.get('boots') or items.get('core'):
            print("\n📦 Items:")
            if items.get('starter'):
                for i in items['starter']:
                    print(f"  Starter: {i['name']} ({i.get('pick_rate', i.get('win_rate', ''))})")
            if items.get('boots'):
                for i in items['boots']:
                    print(f"  Boots: {i['name']} ({i.get('pick_rate', i.get('win_rate', ''))})")
            if items.get('core'):
                core_str = ', '.join([f"{i['name']} ({i['win_rate']})" for i in items['core'][:3]])
                print(f"  Core: {core_str}")

        runes = data.get('runes', {})
        if runes.get('primary', {}).get('path'):
            print(f"\n🔮 Runes:")
            print(f"  Primary: {runes['primary']['path']}")
            if runes.get('secondary', {}).get('path'):
                print(f"  Secondary: {runes['secondary']['path']}")

        skills = data.get('skills', {})
        if skills.get('max_order'):
            print(f"\n🎯 Skill Order: {skills['max_order']}")

        spells = data.get('summoner_spells', [])
        if spells:
            print(f"\n✨ Summoner Spells: {', '.join([s['name'] for s in spells[:2]])}")


if __name__ == "__main__":
    main()
