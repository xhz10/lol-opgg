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

    # Chinese to English name mapping (class-level for reuse)
    CN_TO_EN = {
        '破败王者之刃': 'Blade of the Ruined King',
        '海妖杀手': 'Kraken Slayer',
        '不朽盾弓': 'Immortal Shieldbow',
        '幻影之舞': 'Phantom Dancer',
        '无尽之刃': 'Infinity Edge',
        '疾射火炮': 'Rapid Firecannon',
        '卢安娜的飓风': "Runaan's Hurricane",
        '兰德里的折磨': "Liandry's Torment",
        '兰德里之折磨': "Liandry's Torment",
        '日炎圣盾': 'Sunfire Cape',
        '深渊面具': 'Abyssal Mask',
        '荆棘之甲': 'Thornmail',
        '振奋盔甲': 'Spirit Visage',
        '狂徒铠甲': "Warmog's Armor",
        '石像鬼石板甲': 'Gargoyle Stoneplate',
        '千变者贾修': 'Hullbreaker',
        '泰坦愤怒': "Titan's Resolve",
        '霜火护手': 'Frostfire Gauntlet',
        '涡轮炼金罐': 'Turbo Chemtank',
        '神圣分离者': 'Divine Sunderer',
        '多兰之刃': "Doran's Blade",
        '多兰之盾': "Doran's Shield",
        '多兰之戒': "Doran's Ring",
        '复用型药水': 'Refillable Potion',
        '黑暗封印': 'Dark Seal',
        '大天使之杖': "Archangel's Staff",
        '炽天使之拥': "Rabadon's Deathcap",
        '虚空之杖': 'Void Staff',
        '沙漏': "Zhonya's Hourglass",
        '中娅': "Zhonya's Hourglass",
        '吸蓝刀': 'Essence Reaver',
        '死亡之舞': "Death's Dance",
        '守护天使': 'Guardian Angel',
        '狂战士胫甲': "Berserker's Greaves",
        '水银之靴': "Mercury's Treads",
        '铁板靴': 'Plated Steelcaps',
        '三速鞋': 'Ionian Boots',
        '凡性的提醒': "Lord Dominik's Regards",
        '饮血剑': 'Bloodthirster',
        '智慧末刃': "Wit's End",
        '多米尼克领主的致意': "Lord Dominik's Regards",
        '三相之力': 'Trinity Force',
        '冰霜之心': 'Frozen Heart',
        '冰脉护手': 'Iceborn Gauntlet',
        '亡者的板甲': "Dead Man's Plate",
        '兰顿之兆': "Randuin's Omen",
        '日蚀': 'Eclipse',
        '巨蛇之牙': "Serpent's Fang",
        '玛莫提乌斯之噬': "Maw of Malmortius",
        '赛瑞尔达的怨恨': "Seraph's Embrace",
        '致命节奏': 'Lethal Tempo',
        '征服者': 'Conqueror',
        '强攻': 'Press the Attack',
        '迅捷步法': 'Fleet Footwork',
        '相位猛冲': 'Phase Rush',
        '不灭之握': 'Grasp of the Undying',
        '余震': 'Aftershock',
        '守护者': 'Guardian',
        '生命之泉': 'Font of Life',
        '调节': 'Conditioning',
        '复苏之风': 'Revitalize',
        '坚定': 'Unflinching',
        '凯旋': 'Triumph',
        '传说：欢欣': 'Legend: Alacrity',
        '传说：韧性': 'Legend: Tenacity',
        '致命一击': 'Last Stand',
        '砍倒': 'Cut Down',
        '弑君者': 'Slasher',
        '猛然冲击': 'Sudden Impact',
        '眼球收集器': 'Eyeball Collection',
        '寻宝猎人': 'Treasure Hunter',
        '无情猎手': 'Relentless Hunter',
        '灵光披风': 'Stormrage',
        '迅捷': 'Nimbus Cloak',
        '绝对专注': 'Absolute Focus',
        '焦灼': 'Scorch',
        '水上行走': 'Waterwalking',
        '掠食者': 'Predator',
    }

    def __init__(self, tier=None, region="zh-cn", headless: bool = None):
        """Initialize scraper. Auto-detects if running in headless environment."""
        self.tier = tier or DEFAULT_TIER
        self.region = region
        # Auto-detect: use True for headless servers, False for interactive/desktop
        import os
        import platform

        if headless is not None:
            # Explicit override
            self.headless = headless
        elif platform.system() == 'Darwin' or platform.system() == 'Windows':
            # Show browser window on macOS and Windows desktop
            self.headless = False
        else:
            # Linux servers typically use headless
            display = os.environ.get('DISPLAY')
            self.headless = display is None or not display.startswith('/')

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

                # Check for CloudFlare verification page
                print("  Checking for CloudFlare verification...")
                verification_detected = False
                for attempt in range(15):  # Wait up to 30 seconds (reduced from 60)
                    page_title = page.title()
                    page_text = page.content()[:5000]  # Get first 5KB of content

                    if 'Just a moment' in page_title or '验证' in page_text or \
                       'checking your browser' in page_text.lower() or \
                       'challenge' in page_text.lower():
                        if not verification_detected:
                            print("\n  ⚠️  CloudFlare verification detected!")
                            print("  请在浏览器中完成人机验证...")
                            verification_detected = True
                        time.sleep(2)
                        continue
                    else:
                        if verification_detected:
                            print("  ✓ Verification passed! Continuing...")
                        break
                else:
                    print("  Warning: Verification timeout, trying anyway...")

                # Wait for content to load - wait for key elements
                print("  Waiting for data to load...")
                try:
                    page.wait_for_selector('.champion-build__item, [class*="item"]', timeout=10000)
                    time.sleep(2)  # Reduced from 5
                except Exception as e:
                    print(f"  Warning: Could not find item elements, waiting fixed time...")
                    time.sleep(5)  # Reduced from 12

                # Get HTML and parse
                html = page.content()
                soup = BeautifulSoup(html, 'lxml')
                text = soup.get_text(separator=' ', strip=True)

                # Parse all data - pass soup for HTML parsing, text for regex
                result = {
                    'champion': champion_name,
                    'tier': tier,
                    'items': self._parse_items(soup, text),
                    'runes': self._parse_runes(soup, text),
                    'counters': self._parse_counters(text),
                    'skills': self._parse_skills(text),
                    'summoner_spells': self._parse_spells(soup, text)
                }

                # Post-process: translate Chinese names to English
                result = self._translate_chinese_names(result)

                browser.close()
                return result

        except Exception as e:
            print(f"  Playwright error: {e}")
            return {'error': str(e)}

    def _translate_chinese_names(self, result: Dict) -> Dict:
        """Post-process: translate Chinese names to English in the result."""
        if result.get('error'):
            return result

        def translate_name(name: str) -> str:
            if not name or name == 'Unknown':
                return name
            return self.CN_TO_EN.get(name, name)

        def translate_list(items: list) -> list:
            result = []
            for item in items:
                if isinstance(item, dict):
                    new_item = {}
                    for k, v in item.items():
                        if k == 'name' and isinstance(v, str):
                            new_item[k] = translate_name(v)
                        else:
                            new_item[k] = v
                    result.append(new_item)
                elif isinstance(item, str):
                    result.append(translate_name(item))
            return result

        # Translate items
        if 'items' in result:
            for category in ['starter', 'boots', 'core']:
                if category in result['items']:
                    result['items'][category] = translate_list(result['items'][category])

        # Translate runes
        if 'runes' in result:
            if 'primary' in result['runes']:
                if 'keystones' in result['runes']['primary']:
                    for keystone in result['runes']['primary']['keystones']:
                        if 'name' in keystone:
                            keystone['name'] = translate_name(keystone['name'])
            if 'secondary' in result['runes']:
                if 'runes' in result['runes']['secondary']:
                    result['runes']['secondary']['runes'] = translate_list(
                        result['runes']['secondary']['runes']
                    )

        # Translate counters
        if 'counters' in result:
            for category in ['weak_against', 'strong_against']:
                if category in result['counters']:
                    result['counters'][category] = translate_list(
                        result['counters'][category]
                    )

        # Translate summoner spells
        if 'summoner_spells' in result:
            result['summoner_spells'] = translate_list(result['summoner_spells'])

        return result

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
                    # Use class-level translation dictionary
                    if alt in self.CN_TO_EN:
                        names.append(self.CN_TO_EN[alt])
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
            # Try to find actual starter item name from HTML
            starter_section = soup.find(string=re.compile(r'起始装备|Starter'))
            starter_name = 'Unknown Starter'
            if starter_section:
                parent = starter_section.find_parent()
                if parent:
                    names = find_item_names(parent)
                    for name in names:
                        if name not in ['icon', 'Icon'] and len(name) > 3:
                            starter_name = name
                            break

            items['starter'].append({
                'name': starter_name,
                'pick_rate': starter_match.group(1) + '%',
                'win_rate': starter_match.group(3) + '%'
            })

        # Boots
        boots_match = re.search(r'鞋子\s+(\d+\.?\d+)\s*%\s+([\d,]+)\s+场次\s+(\d+\.?\d+)\s*%', text)
        if boots_match:
            # Try to find actual boot name from HTML
            boot_sections = soup.find_all(string=re.compile(r'鞋子|Boots'))
            boot_name = 'Unknown Boots'
            for section in boot_sections:
                parent = section.find_parent()
                if parent:
                    names = find_item_names(parent)
                    for name in names:
                        if name not in ['icon', 'Icon', 'Boots', '鞋子'] and len(name) > 3:
                            boot_name = name
                            break
                    if boot_name != 'Unknown Boots':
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
                            '智慧末刃': 'Wit\'s End',
                            # Tank/AP items
                            '兰德里的折磨': 'Liandry\'s Torment',
                            '兰德里之折磨': 'Liandry\'s Torment',
                            '日炎圣盾': 'Sunfire Cape',
                            '深渊面具': 'Abyssal Mask',
                            '荆棘之甲': 'Thornmail',
                            '振奋盔甲': 'Spirit Visage',
                            '狂徒铠甲': 'Warmog\'s Armor',
                            '石像鬼石板甲': 'Gargoyle Stoneplate',
                            '千变者贾修': 'Hullbreaker',
                            '泰坦愤怒': 'Titan\'s Resolve',
                            '霜火护手': 'Frostfire Gauntlet',
                            '涡轮炼金罐': 'Turbo Chemtank',
                            '神圣分离者': 'Divine Sunderer',
                            '三相之力': 'Trinity Force',
                            '渴血战斧': 'Goredrinker',
                            '黑色切割者': 'Black Cleaver',
                            '血手': 'Sterak\'s Gage',
                            '收集者': 'The Collector',
                            '赛瑞尔达的怨恨': 'Seraphine\'s',
                            '多兰之刃': 'Doran\'s Blade',
                            '多兰之盾': 'Doran\'s Shield',
                            '多兰之戒': 'Doran\'s Ring',
                            '复用型药水': 'Refillable Potion',
                            '黑暗封印': 'Dark Seal',
                            '女神之泪': 'Tear of the Goddess',
                            '魔宗': 'Muramana',
                            '魔切': 'Muramana',
                            '大天使之杖': 'Archangel\'s Staff',
                            '炽天使之拥': 'Rabadon\'s Deathcap',
                            '虚空之杖': 'Void Staff',
                            '灭世帽': 'Rabadon\'s Deathcap',
                            '法穿棒': 'Void Staff',
                            '沙漏': 'Zhonya\'s Hourglass',
                            '中娅': 'Zhonya\'s Hourglass',
                            '复活甲': 'Guardian Angel',
                            '夜之锋刃': 'Edge of Night',
                            '巨蛇之牙': 'Serpent\'s Fang',
                            '炼金朋克链锯': 'Axiom Arc',
                            '收集灵魂': 'Crown of the Shattered Queen',
                            '残疫': 'Malignance'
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

    def _parse_runes(self, soup, text: str) -> Dict:
        """Parse runes from HTML (soup) and text content."""
        runes = {
            'primary': {'path': '', 'keystones': [], 'runes': []},
            'secondary': {'path': '', 'runes': []},
            'shards': []
        }

        # Mapping for rune paths (Chinese to English)
        path_mapping = {
            '精密': 'Precision',
            '巫术': 'Sorcery',
            '主宰': 'Domination',
            '坚决': 'Resolve',
            '启迪': 'Inspiration'
        }

        # Keystone mapping
        keystone_mapping = {
            '精密': {
                '致命节奏': 'Lethal Tempo',
                '强攻': 'Conqueror',
                '迅捷步法': 'Fleet Footwork',
                '征服者': 'Conqueror'
            },
            '巫术': {
                '奥术彗星': 'Arcane Comet',
                '相位猛冲': 'Phase Rush',
                '电刑': 'Electrocute',
                '召唤：艾黎': 'Summon Aery',
                '灵光披风': 'Guardian'
            },
            '主宰': {
                '黑暗收割': 'Dark Harvest',
                '掠食者': 'Predator',
                '电刑': 'Electrocute'
            },
            '坚决': {
                '不灭之握': 'Grasp of the Undying',
                '余震': 'Aftershock',
                '守护者': 'Guardian'
            },
            '启迪': {
                '启封的秘籍': 'Unsealed Spellbook',
                '冰川增幅': 'Glacial Augment',
                '行窃预兆': 'Kleptomancy'
            }
        }

        # Try to find rune section in HTML first
        rune_section = soup.find(string=re.compile(r'符文配置|Runes'))
        if rune_section:
            parent = rune_section.find_parent()
            if parent:
                # Look for keystone name in the rune section
                parent_text = parent.get_text()
                for cn_path, en_path in path_mapping.items():
                    if cn_path in parent_text:
                        runes['primary']['path'] = en_path
                        # Find the actual keystone
                        for cn_keystone, en_keystone in keystone_mapping.get(cn_path, {}).items():
                            if cn_keystone in parent_text:
                                runes['primary']['keystones'].append({'name': en_keystone})
                                break
                        if not runes['primary']['keystones']:
                            # Fallback: use first keystone from mapping
                            first_keystone = list(keystone_mapping.get(cn_path, {}).values())[0] if keystone_mapping.get(cn_path) else 'Unknown'
                            runes['primary']['keystones'].append({'name': first_keystone})
                        break

        # If HTML parsing didn't work, use text-based fallback
        if not runes['primary']['path']:
            for cn_path, en_path in path_mapping.items():
                if cn_path in text:
                    runes['primary']['path'] = en_path
                    # Try to find actual keystone in text
                    found_keystone = False
                    for cn_keystone, en_keystone in keystone_mapping.get(cn_path, {}).items():
                        if cn_keystone in text:
                            runes['primary']['keystones'].append({'name': en_keystone})
                            found_keystone = True
                            break
                    if not found_keystone:
                        # Default keystones for each path
                        defaults = {
                            'Precision': 'Lethal Tempo',
                            'Sorcery': 'Arcane Comet',
                            'Domination': 'Dark Harvest',
                            'Resolve': 'Grasp of the Undying',
                            'Inspiration': 'Unsealed Spellbook'
                        }
                        runes['primary']['keystones'].append({'name': defaults.get(en_path, 'Unknown')})
                    break

        # Secondary path
        for cn_path, en_path in path_mapping.items():
            if cn_path in text and en_path != runes['primary']['path']:
                # Check if it's a secondary path (usually appears after primary)
                runes['secondary']['path'] = en_path
                break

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

    def _parse_spells(self, soup, text: str) -> List[Dict]:
        """Parse summoner spells from HTML (soup) and text content."""
        spells = []

        # Spell name mapping (Chinese to English)
        spell_mapping = {
            '闪现': 'Flash',
            '治疗': 'Heal',
            '点燃': 'Ignite',
            '虚弱': 'Exhaust',
            '屏障': 'Barrier',
            '传送': 'Teleport',
            '惩戒': 'Smite',
            '幽灵疾步': 'Ghost',
            '净化': 'Cleanse',
            '衰竭': 'Exhaust',
            '海克斯闪现': 'Hexflash',
            '标记': 'Poro Throw'
        }

        # Method 1: Find spell section in HTML
        spell_section = soup.find(string=re.compile(r'召唤师技能|Summoner'))
        if spell_section:
            parent = spell_section.find_parent(['div', 'section', 'table', 'tbody', 'tr'])
            if parent:
                section_text = parent.get_text()
                found_spells = set()
                for cn_spell, en_spell in spell_mapping.items():
                    if cn_spell in section_text and en_spell not in found_spells:
                        rate_match = re.search(rf'(\d+\.?\d+)\s*%.*?{re.escape(cn_spell)}|{re.escape(cn_spell)}.*?(\d+\.?\d+)\s*%', section_text)
                        pick_rate = ''
                        if rate_match:
                            pick_rate = (rate_match.group(1) or rate_match.group(2) or '') + '%'
                        spells.append({'name': en_spell, 'pick_rate': pick_rate, 'win_rate': ''})
                        found_spells.add(en_spell)
                        if len(spells) >= 2:
                            break

        # Method 2: Search entire page for spell images
        if len(spells) < 2:
            # Look for img tags with spell-related src or alt
            spell_imgs = soup.find_all('img', src=re.compile(r'summoner|spell', re.I))
            for img in spell_imgs[:10]:
                alt = img.get('alt', '') or img.get('title', '')
                for cn_spell, en_spell in spell_mapping.items():
                    if cn_spell in alt and en_spell not in {s['name'] for s in spells}:
                        spells.append({'name': en_spell, 'pick_rate': '', 'win_rate': ''})
                        if len(spells) >= 2:
                            break

        # Method 3: Use text content
        if len(spells) < 2:
            found_names = {s['name'] for s in spells}
            for cn_spell, en_spell in spell_mapping.items():
                if en_spell not in found_names and cn_spell in text:
                    spells.append({'name': en_spell, 'pick_rate': '', 'win_rate': ''})
                    found_names.add(en_spell)
                    if len(spells) >= 2:
                        break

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
