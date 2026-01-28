"""OP.GG HTML scraper for champion data using Chinese site."""

import re
import time
import sys
from pathlib import Path
from typing import Dict, List, Optional
import requests
from bs4 import BeautifulSoup

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.config import (
    DEFAULT_TIER,
    TIER_MAPPING,
    REQUEST_TIMEOUT,
    REQUEST_DELAY,
    USER_AGENT
)
from scripts.cache_manager import CacheManager


class OPGGHTMLScraper:
    """Fetches champion data from op.gg HTML pages (Chinese site)."""

    def __init__(self, tier=None, region="zh-cn"):
        """
        Initialize scraper.

        Args:
            tier: Rank tier (default: platinum_plus)
            region: Region prefix (zh-cn, en, etc.)
        """
        self.tier = tier or DEFAULT_TIER
        self.region = region
        self.cache = CacheManager()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Referer': 'https://op.gg/',
            'Sec-Ch-Ua': '"Chromium";v="120", "Not_A Brand";v="99"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"macOS"',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'same-origin',
            'Sec-Fetch-User': '?1',
            'Upgrade-Insecure-Requests': '1'
        })

    def get_champion_data(self, champion_name: str, tier: str = None, use_cache: bool = True) -> Dict:
        """
        Fetch comprehensive champion data.

        Args:
            champion_name: English champion name
            tier: Rank tier (default from init)
            use_cache: Whether to use cache

        Returns:
            Dict with items, runes, counters, skills, summoner_spells
        """
        tier = tier or self.tier

        # Check cache first
        cache_key = f"{champion_name}_{tier}"
        if use_cache:
            cached = self.cache.get(cache_key)
            if cached:
                print(f"Using cached data for {champion_name}")
                return cached

        # Fetch from HTML
        print(f"Fetching data for: {champion_name} (tier: {tier})")

        try:
            data = self._fetch_from_html(champion_name, tier)

            if data and not data.get('error'):
                result = data
            else:
                result = self._get_fallback_data(champion_name, tier)

            # Cache the result
            self.cache.set(cache_key, result)

            # Rate limiting
            if not data.get('error'):
                time.sleep(REQUEST_DELAY)

            return result

        except Exception as e:
            print(f"Error fetching data: {e}")
            result = self._get_fallback_data(champion_name, tier)
            self.cache.set(cache_key, result)
            return result

    def _fetch_from_html(self, champion_name: str, tier: str, max_retries: int = 3) -> Dict:
        """Fetch data from op.gg HTML page with retry logic."""
        # Use Chinese site URL format
        url = f"https://op.gg/{self.region}/lol/champions/{champion_name}/build?tier={tier}&type=ranked"

        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=REQUEST_TIMEOUT)

                # Handle 202 (Processing) - wait and retry
                if response.status_code == 202:
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 2
                        print(f"Got 202, waiting {wait_time}s before retry...")
                        time.sleep(wait_time)
                        continue
                    else:
                        print(f"Still getting 202 after {max_retries} attempts")

                if response.status_code != 200:
                    print(f"HTTP {response.status_code} for {url}")
                    return {'error': f'HTTP {response.status_code}'}

                soup = BeautifulSoup(response.text, 'lxml')

                # Parse data from HTML
                return {
                    'champion': champion_name,
                    'tier': tier,
                    'items': self._extract_items(soup),
                    'runes': self._extract_runes(soup),
                    'counters': self._extract_counters(soup),
                    'skills': self._extract_skills(soup),
                    'summoner_spells': self._extract_summoner_spells(soup)
                }

            except Exception as e:
                print(f"HTML fetch error (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(1)
                    continue
                return {'error': str(e)}

        return {'error': 'Max retries exceeded'}

    def _extract_items(self, soup: BeautifulSoup) -> Dict:
        """Extract items from HTML."""
        items = {'starter': [], 'boots': [], 'core': []}

        # Look for items in various HTML structures
        # OP.GG uses specific CSS classes for item tables

        # Starter items - look for "起始装备" or similar section
        starter_section = soup.find(text=re.compile(r'起始装备|Starter'))
        if starter_section:
            table = self._find_parent_table(starter_section)
            if table:
                for row in table.find_all('tr')[1:3]:  # Skip header, get first 2 items
                    cells = row.find_all('td')
                    if cells:
                        item_cell = cells[0] if cells else None
                        if item_cell:
                            # Extract item name
                            name_elem = item_cell.find(['span', 'div', 'a'], class_=re.compile(r'name|title|item'))
                            win_rate_elem = cells[-1] if len(cells) > 1 else None

                            name = name_elem.get_text(strip=True) if name_elem else item_cell.get_text(strip=True)
                            win_rate = win_rate_elem.get_text(strip=True) if win_rate_elem else ''

                            if name and name not in ['', '起始装备']:
                                items['starter'].append({'name': name, 'win_rate': win_rate})

        # Boots - look for "鞋子" section
        boots_section = soup.find(text=re.compile(r'鞋子|Boots'))
        if boots_section:
            table = self._find_parent_table(boots_section)
            if table:
                for row in table.find_all('tr')[1:3]:
                    cells = row.find_all('td')
                    if cells and len(cells) > 0:
                        name = cells[0].get_text(strip=True)
                        win_rate = cells[-1].get_text(strip=True) if len(cells) > 1 else ''
                        if name:
                            items['boots'].append({'name': name, 'win_rate': win_rate})

        # Core items - look for "核心出装" or "Builds" section
        core_section = soup.find(text=re.compile(r'核心出装|Core|Builds'))
        if core_section:
            table = self._find_parent_table(core_section)
            if table:
                for row in table.find_all('tr')[1:6]:  # Get top 5 core items
                    cells = row.find_all('td')
                    if cells and len(cells) > 0:
                        name = cells[0].get_text(strip=True)
                        win_rate = cells[-1].get_text(strip=True) if len(cells) > 1 else ''
                        if name:
                            items['core'].append({'name': name, 'win_rate': win_rate})

        # If HTML parsing failed, try to find from script JSON data
        if not items['starter'] and not items['core']:
            return self._extract_items_from_json(soup)

        return items

    def _extract_items_from_json(self, soup: BeautifulSoup) -> Dict:
        """Extract items from embedded JSON data in script tags."""
        items = {'starter': [], 'boots': [], 'core': []}

        scripts = soup.find_all('script')
        for script in scripts:
            if script.string:
                # Look for JSON data patterns
                if 'items' in script.string.lower() or 'build' in script.string.lower():
                    try:
                        # Try to extract JSON-like structures
                        # This is a simplified approach - actual implementation may need regex
                        data_str = script.string
                        if '"starter"' in data_str or '"core"' in data_str:
                            # Found JSON data - would need proper parsing
                            pass
                    except:
                        pass

        return items

    def _extract_runes(self, soup: BeautifulSoup) -> Dict:
        """Extract runes from HTML."""
        runes = {
            'primary': {'path': '', 'keystones': [], 'runes': []},
            'secondary': {'path': '', 'runes': []},
            'shards': []
        }

        # Look for rune sections
        # OP.GG typically has rune data in specific containers

        # Try to find primary/secondary rune paths
        for section_name in ['主系', 'Primary', '副系', 'Secondary']:
            section = soup.find(text=re.compile(section_name))
            if section:
                parent = section.find_parent(['div', 'section'])
                if parent:
                    path_elem = parent.find(['span', 'div'], class_=re.compile(r'path|title|name'))
                    if path_elem:
                        path_name = path_elem.get_text(strip=True)
                        if 'primary' in section_name.lower() or '主' in section_name:
                            runes['primary']['path'] = path_name
                        else:
                            runes['secondary']['path'] = path_name

        # Look for keystone runes
        keystone_sections = soup.find_all(['div', 'span'], class_=re.compile(r'keystone|perk'))
        for elem in keystone_sections[:3]:
            name = elem.get_text(strip=True)
            if name and len(name) < 30:  # Reasonable name length
                runes['primary']['keystones'].append({'name': name})

        return runes

    def _extract_counters(self, soup: BeautifulSoup) -> Dict:
        """Extract counter picks from HTML."""
        counters = {'weak_against': [], 'strong_against': []}

        # Look for "难对付" or "Weak Against" section
        weak_section = soup.find(text=re.compile(r'难对付|Weak Against|劣势'))
        if weak_section:
            parent = weak_section.find_parent(['div', 'section', 'ul'])
            if parent:
                for item in parent.find_all(['li', 'div'], limit=5):
                    text = item.get_text(strip=True)
                    # Extract champion name and win rate
                    match = re.search(r'([A-Z][a-z]+)\s*\((\d+\.?\d*%)', text)
                    if match:
                        counters['weak_against'].append({
                            'champion': match.group(1),
                            'win_rate': match.group(2)
                        })

        # Look for "好对付" or "Strong Against" section
        strong_section = soup.find(text=re.compile(r'好对付|Strong Against|优势'))
        if strong_section:
            parent = strong_section.find_parent(['div', 'section', 'ul'])
            if parent:
                for item in parent.find_all(['li', 'div'], limit=5):
                    text = item.get_text(strip=True)
                    match = re.search(r'([A-Z][a-z]+)\s*\((\d+\.?\d*%)', text)
                    if match:
                        counters['strong_against'].append({
                            'champion': match.group(1),
                            'win_rate': match.group(2)
                        })

        return counters

    def _extract_skills(self, soup: BeautifulSoup) -> Dict:
        """Extract skill order from HTML."""
        skills = {'order': [], 'max_order': ''}

        # Look for skill order section
        skill_section = soup.find(text=re.compile(r'技能加点|Skill Order|Skills'))
        if skill_section:
            parent = skill_section.find_parent(['div', 'section', 'table'])
            if parent:
                # Look for skill sequence like Q W E E W Q...
                text = parent.get_text()
                # Find pattern of Q/W/E/R sequence
                match = re.search(r'([QWER]\s*){10,}', text)
                if match:
                    skill_sequence = match.group(1).split()
                    skills['order'] = skill_sequence

                    # Determine max order
                    from collections import Counter
                    counts = Counter(skill_sequence)
                    # Order by count (R typically has lowest count since it's only at 6/11/16)
                    ordered = sorted(counts.items(), key=lambda x: -x[1])
                    skills['max_order'] = ' > '.join([s[0] for s in ordered])

        # Fallback: try to find in webReader-style text
        if not skills['order']:
            # Look for pattern like Q W E E W Q Q Q R Q W Q W R W W E E
            all_text = soup.get_text()
            match = re.search(r'([QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER]\s+[QWER])', all_text)
            if match:
                skills['order'] = match.group(1).split()
                skills['max_order'] = 'R > Q > W > E'

        return skills

    def _extract_summoner_spells(self, soup: BeautifulSoup) -> List[Dict]:
        """Extract summoner spells from HTML."""
        spells = []

        # Look for summoner spells section
        spell_section = soup.find(text=re.compile(r'召唤师技能|Summoner Spells?'))
        if spell_section:
            parent = spell_section.find_parent(['div', 'section', 'table'])
            if parent:
                # Look for spell names like Flash, Heal, Ignite, etc.
                spell_names = ['Flash', 'Heal', 'Ignite', 'Exhaust', 'Barrier', 'Teleport', 'Smite', 'Ghost', 'Cleanse']
                for name in spell_names:
                    if name in parent.get_text():
                        spells.append({'name': name, 'pick_rate': '', 'win_rate': ''})
                        if len(spells) >= 2:
                            break

        # Fallback - return placeholder if parsing failed
        if not spells:
            spells = [
                {'name': 'Flash', 'pick_rate': '', 'win_rate': ''},
                {'name': 'Heal', 'pick_rate': '', 'win_rate': ''}
            ]

        return spells

    def _find_parent_table(self, element):
        """Find the parent table/section containing data."""
        parent = element.parent
        for _ in range(10):  # Max 10 levels up
            if parent is None:
                return None
            if parent.name in ['table', 'tbody', 'section']:
                return parent
            parent = parent.parent
        return None

    def _get_fallback_data(self, champion_name: str, tier: str) -> Dict:
        """Return fallback/placeholder data when scraping fails."""
        return {
            'champion': champion_name,
            'tier': tier,
            'items': {
                'starter': [{'name': 'Unknown - Check op.gg', 'win_rate': ''}],
                'boots': [{'name': 'Unknown - Check op.gg', 'win_rate': ''}],
                'core': [{'name': 'Unknown - Check op.gg', 'win_rate': ''}]
            },
            'runes': {
                'primary': {'path': 'Unknown', 'keystones': [], 'runes': []},
                'secondary': {'path': 'Unknown', 'runes': []},
                'shards': []
            },
            'counters': {
                'weak_against': [],
                'strong_against': []
            },
            'skills': {
                'order': [],
                'max_order': ''
            },
            'summoner_spells': [
                {'name': 'Flash', 'pick_rate': ''},
                {'name': 'Unknown', 'pick_rate': ''}
            ],
            'note': 'HTML scraping failed. Please visit https://op.gg for latest data.'
        }

    def parse_tier(self, tier_input: str) -> str:
        """
        Parse Chinese tier name to English.

        Args:
            tier_input: Chinese or English tier name

        Returns:
            English tier name for op.gg URL
        """
        if not tier_input:
            return self.tier

        # Normalize
        tier_input = tier_input.lower().strip().replace('+', '_plus').replace(' ', '_')

        # Check direct mapping
        if tier_input in TIER_MAPPING.values():
            return tier_input

        # Try Chinese mapping
        return TIER_MAPPING.get(tier_input, self.tier)


def main():
    """CLI for opgg HTML scraper."""
    import argparse

    parser = argparse.ArgumentParser(description="OP.GG HTML scraper")
    parser.add_argument("--champion", required=True, help="Champion name (English)")
    parser.add_argument("--tier", help="Rank tier (e.g., gold, platinum_plus)")
    parser.add_argument("--no-cache", action="store_true", help="Bypass cache")
    parser.add_argument("--format", choices=["json", "pretty"], default="pretty",
                       help="Output format")

    args = parser.parse_args()

    scraper = OPGGHTMLScraper()

    # Parse tier
    tier = scraper.parse_tier(args.tier) if args.tier else None

    # Fetch data
    data = scraper.get_champion_data(args.champion, tier=tier, use_cache=not args.no_cache)

    if 'error' in data:
        print(f"Error: {data['error']}")
        return

    # Output
    if args.format == "json":
        import json
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        # Pretty print
        print(f"\n=== {data.get('champion', 'Unknown').title()} Build Guide ===")
        print(f"Tier: {data.get('tier', 'N/A')}")

        if data.get('note'):
            print(f"⚠️ {data['note']}")

        # Items
        items = data.get('items', {})
        print("\n📦 Items:")
        if items.get('starter'):
            print(f"  Starter: {', '.join([i['name'] for i in items['starter'][:2]])}")
        if items.get('boots'):
            print(f"  Boots: {', '.join([i['name'] for i in items['boots'][:2]])}")
        if items.get('core'):
            print(f"  Core: {', '.join([i['name'] for i in items['core'][:3]])}")

        # Runes
        runes = data.get('runes', {})
        if runes.get('primary', {}).get('path'):
            print(f"\n🔮 Runes:")
            print(f"  Primary: {runes['primary']['path']}")
            print(f"  Secondary: {runes['secondary'].get('path', 'Unknown')}")

        # Skills
        skills = data.get('skills', {})
        if skills.get('max_order'):
            print(f"\n🎯 Skill Order: {skills['max_order']}")

        # Summoner Spells
        spells = data.get('summoner_spells', [])
        if spells:
            print(f"\n✨ Summoner Spells: {', '.join([s['name'] for s in spells[:2]])}")


if __name__ == "__main__":
    main()
