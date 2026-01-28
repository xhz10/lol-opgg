"""OP.GG API client for champion data."""

import time
import sys
from pathlib import Path
from typing import Dict, List
import requests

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


class OPGGScraper:
    """Fetches champion data from op.gg API."""

    def __init__(self, tier=None):
        """
        Initialize scraper.

        Args:
            tier: Rank tier (default: platinum_plus)
        """
        self.tier = tier or DEFAULT_TIER
        self.cache = CacheManager()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': USER_AGENT,
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Origin': 'https://www.op.gg',
            'Referer': 'https://www.op.gg/'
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

        # Fetch from API
        print(f"Fetching data for: {champion_name} (tier: {tier})")

        try:
            # Try op.gg's champion API endpoints
            data = self._fetch_from_api(champion_name, tier)

            if data and not data.get('error'):
                result = data
            else:
                # Return fallback data structure
                result = self._get_fallback_data(champion_name, tier)

            # Cache the result (including fallback data)
            self.cache.set(cache_key, result)

            # Rate limiting only for successful API calls
            if not data.get('error'):
                time.sleep(REQUEST_DELAY)

            return result

        except Exception as e:
            print(f"Error fetching data: {e}")
            result = self._get_fallback_data(champion_name, tier)
            self.cache.set(cache_key, result)
            return result

    def _fetch_from_api(self, champion_name: str, tier: str) -> Dict:
        """Fetch data using multiple methods in priority order."""
        # Priority 1: Try Playwright (bypasses CloudFront)
        print("Trying Playwright scraper (requires visible browser)...")
        try:
            from scripts.opgg_playwright_scraper import OPGGPlaywrightScraper
            playwright_scraper = OPGGPlaywrightScraper(tier=tier, headless=False)
            return playwright_scraper._fetch_with_playwright(champion_name, tier)
        except Exception as e:
            print(f"Playwright failed: {e}")

        # Priority 2: Try API endpoints
        print("Trying API endpoints...")
        base_urls = [
            f"https://op.gg/api/v1.0/internal/bypass/champions/{champion_name}/build",
            f"https://op.gg/api/v1.0/internal/bypass/champions/{champion_name}",
            f"https://www.op.gg/api/v1.0/internal/bypass/champions/{champion_name}/build?tier={tier}",
        ]

        for url in base_urls:
            try:
                response = self.session.get(url, timeout=REQUEST_TIMEOUT)
                if response.status_code == 200:
                    json_data = response.json()
                    return self._parse_api_response(json_data, champion_name, tier)
            except Exception as e:
                continue

        # All methods failed
        return {'error': 'All scraping methods failed'}

    def _parse_api_response(self, json_data: dict, champion_name: str, tier: str) -> Dict:
        """Parse API response into standard format."""
        # This is a simplified parser - actual API structure may vary
        data = {
            'champion': champion_name,
            'tier': tier,
            'items': self._extract_items_from_api(json_data),
            'runes': self._extract_runes_from_api(json_data),
            'counters': self._extract_counters_from_api(json_data),
            'skills': self._extract_skills_from_api(json_data),
            'summoner_spells': self._extract_spells_from_api(json_data)
        }
        return data

    def _extract_items_from_api(self, data: dict) -> Dict:
        """Extract items from API response."""
        items = {'starter': [], 'boots': [], 'core': []}

        # Try various API structures
        if 'items' in data:
            for item_type in ['starter', 'boots', 'core', 'recommended']:
                if item_type in data['items']:
                    for item in data['items'][item_type][:5]:
                        items[item_type if item_type in items else 'core'].append({
                            'name': item.get('name', item.get('id', '')),
                            'win_rate': item.get('win_rate', '')
                        })

        return items

    def _extract_runes_from_api(self, data: dict) -> Dict:
        """Extract runes from API response."""
        runes = {
            'primary': {'path': '', 'keystones': [], 'runes': []},
            'secondary': {'path': '', 'runes': []},
            'shards': []
        }

        if 'runes' in data:
            rune_data = data['runes']
            runes['primary']['path'] = rune_data.get('primary_path', rune_data.get('primary_style', ''))
            runes['secondary']['path'] = rune_data.get('secondary_path', rune_data.get('secondary_style', ''))

            for keystone in rune_data.get('keystones', [])[:3]:
                runes['primary']['keystones'].append({'name': keystone.get('name', '')})

            for rune in rune_data.get('primary_runes', [])[:4]:
                runes['primary']['runes'].append({'name': rune.get('name', '')})

            for rune in rune_data.get('secondary_runes', [])[:2]:
                runes['secondary']['runes'].append({'name': rune.get('name', '')})

        return runes

    def _extract_counters_from_api(self, data: dict) -> Dict:
        """Extract counter picks from API response."""
        counters = {'weak_against': [], 'strong_against': []}

        if 'counters' in data or 'matchups' in data:
            matchup_data = data.get('counters', data.get('matchups', {}))

            for matchup in matchup_data.get('weak_against', [])[:5]:
                counters['weak_against'].append({
                    'champion': matchup.get('name', matchup.get('champion', '')),
                    'win_rate': matchup.get('win_rate', '')
                })

            for matchup in matchup_data.get('strong_against', [])[:5]:
                counters['strong_against'].append({
                    'champion': matchup.get('name', matchup.get('champion', '')),
                    'win_rate': matchup.get('win_rate', '')
                })

        return counters

    def _extract_skills_from_api(self, data: dict) -> Dict:
        """Extract skill order from API response."""
        skills = {'order': [], 'max_order': ''}

        if 'skills' in data:
            skill_data = data['skills']
            skills['order'] = skill_data.get('order', skill_data.get('sequence', []))
            skills['max_order'] = skill_data.get('max_order', '')

        return skills

    def _extract_spells_from_api(self, data: dict) -> List[Dict]:
        """Extract summoner spells from API response."""
        spells = []

        if 'summoner_spells' in data:
            for spell in data['summoner_spells'][:2]:
                spells.append({
                    'name': spell.get('name', ''),
                    'win_rate': spell.get('win_rate', ''),
                    'pick_rate': spell.get('pick_rate', '')
                })

        return spells

    def _get_fallback_data(self, champion_name: str, tier: str) -> Dict:
        """Return fallback/placeholder data when API is unavailable."""
        # Generate op.gg URL for direct access
        # For tiers with _plus, keep as is (e.g., platinum_plus)
        tier_url = tier if tier else 'platinum_plus'
        direct_url = f"https://op.gg/zh-cn/lol/champions/{champion_name}/build?tier={tier_url}&type=ranked"

        return {
            'champion': champion_name,
            'tier': tier,
            'direct_url': direct_url,
            'note': f'API unavailable due to anti-bot protection. Please visit: {direct_url}',
            'items': {
                'starter': [
                    {'name': 'Visit op.gg for data', 'win_rate': ''}
                ],
                'boots': [],
                'core': []
            },
            'runes': {
                'primary': {'path': 'See op.gg', 'keystones': [], 'runes': []},
                'secondary': {'path': 'See op.gg', 'runes': []},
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
            'summoner_spells': []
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
    """CLI for opgg scraper."""
    import argparse

    parser = argparse.ArgumentParser(description="OP.GG scraper")
    parser.add_argument("--champion", required=True, help="Champion name (English)")
    parser.add_argument("--tier", help="Rank tier (e.g., gold_plus, platinum_plus)")
    parser.add_argument("--no-cache", action="store_true", help="Bypass cache")
    parser.add_argument("--format", choices=["json", "pretty"], default="pretty",
                       help="Output format")

    args = parser.parse_args()

    scraper = OPGGScraper()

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
            note = data['note']
            if 'op.gg' in note:
                print(f"\n📺 Direct Link: {data.get('direct_url', note)}")
                print(f"⚠️ {note}")
            else:
                print(f"⚠️ {note}")

        # Items
        items = data.get('items', {})
        if items.get('starter') and items['starter'][0].get('name') != 'Visit op.gg for data':
            print("\n📦 Items:")
            if items.get('starter'):
                starter_items = []
                for i in items['starter']:
                    name = i['name']
                    if i.get('win_rate'):
                        name += f" ({i.get('win_rate')})"
                    starter_items.append(name)
                print(f"  Starter: {', '.join(starter_items)}")
            if items.get('boots'):
                print(f"  Boots: {', '.join([i['name'] for i in items['boots']])}")
            if items.get('core'):
                core_items = []
                for i in items['core']:
                    name = i['name']
                    if i.get('win_rate'):
                        name += f" ({i.get('win_rate')})"
                    core_items.append(name)
                print(f"  Core: {', '.join(core_items)}")

        # Runes
        runes = data.get('runes', {})
        if runes.get('primary', {}).get('path') and runes['primary']['path'] != 'See op.gg':
            print(f"\n🔮 Runes:")
            if runes.get('primary', {}).get('path'):
                primary = runes['primary']
                keystones = ', '.join([k['name'] for k in primary.get('keystones', [])])
                print(f"  Primary: {primary['path']} ({keystones})")
            if runes.get('secondary', {}).get('path'):
                print(f"  Secondary: {runes['secondary']['path']}")

        # Counters
        counters = data.get('counters', {})
        if counters.get('weak_against'):
            print(f"\n⚠️ Weak Against:")
            for c in counters['weak_against'][:5]:
                print(f"  - {c.get('champion', 'Unknown')} ({c.get('win_rate', 'N/A')})")
        if counters.get('strong_against'):
            print(f"\n✅ Strong Against:")
            for c in counters['strong_against'][:5]:
                print(f"  - {c.get('champion', 'Unknown')} ({c.get('win_rate', 'N/A')})")

        # Skills
        skills = data.get('skills', {})
        if skills.get('max_order'):
            print(f"\n🎯 Skill Order: {skills['max_order']}")

        # Summoner Spells
        spells = data.get('summoner_spells', [])
        if spells:
            print(f"\n✨ Summoner Spells: {', '.join([s['name'] for s in spells])}")


if __name__ == "__main__":
    main()
