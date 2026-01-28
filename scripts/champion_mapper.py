"""Champion name mapper - Chinese/English name conversion."""

import json
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.config import CHAMPIONS_FILE


class ChampionMapper:
    """Maps between Chinese and English champion names."""

    def __init__(self):
        self.mapping = self._load_mapping()

    def _load_mapping(self):
        """Load champion name mapping from JSON file."""
        try:
            with open(CHAMPIONS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Warning: Champion mapping file not found at {CHAMPIONS_FILE}")
            return {}

    def to_english(self, name):
        """
        Convert Chinese or abbreviated champion name to English.

        Args:
            name: Champion name in Chinese, English, or abbreviation

        Returns:
            English champion name (lowercase) or None if not found
        """
        if not name:
            return None

        # Normalize input
        normalized = name.lower().strip()

        # If already English, return as is
        if normalized in self.mapping.values():
            return normalized

        # Try to find in mapping
        return self.mapping.get(normalized) or self.mapping.get(name)

    def is_valid_champion(self, name):
        """Check if a name is a valid champion (Chinese or English)."""
        if not name:
            return False

        normalized = name.lower().strip()

        # Check if it's a Chinese name or English name
        return normalized in self.mapping or normalized in self.mapping.values()

    def get_all_champions(self):
        """Get list of all English champion names."""
        return list(set(self.mapping.values()))


def main():
    """CLI for champion mapper."""
    import argparse

    parser = argparse.ArgumentParser(description="Map champion names")
    parser.add_argument("--name", help="Champion name to convert")
    parser.add_argument("--list", action="store_true", help="List all champions")

    args = parser.parse_args()

    mapper = ChampionMapper()

    if args.list:
        champions = sorted(mapper.get_all_champions())
        print(f"Total champions: {len(champions)}")
        for champ in champions:
            print(f"  - {champ}")
    elif args.name:
        english = mapper.to_english(args.name)
        if english:
            print(f"'{args.name}' -> '{english}'")
        else:
            print(f"Champion '{args.name}' not found")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
