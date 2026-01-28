"""Cache management for champion data."""

import json
import time
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.config import CACHE_DIR, CACHE_TTL


class CacheManager:
    """Manages cached champion data with TTL support."""

    def __init__(self, ttl=None):
        """
        Initialize cache manager.

        Args:
            ttl: Time-to-live in seconds (default: from config)
        """
        self.ttl = ttl or CACHE_TTL
        self.cache_dir = CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _get_cache_path(self, key):
        """Get the cache file path for a key."""
        # Sanitize key for filename
        safe_key = key.replace('/', '_').replace('\\', '_')
        return self.cache_dir / f"{safe_key}.json"

    def get(self, key):
        """
        Get cached data if not expired.

        Args:
            key: Cache key

        Returns:
            Cached data dict or None if expired/not found
        """
        cache_path = self._get_cache_path(key)

        if not cache_path.exists():
            return None

        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                cache_entry = json.load(f)

            # Check if expired
            cached_time = cache_entry.get('timestamp', 0)
            if time.time() - cached_time > self.ttl:
                # Cache expired
                cache_path.unlink()
                return None

            return cache_entry.get('data')

        except (json.JSONDecodeError, IOError) as e:
            print(f"Cache read error: {e}")
            return None

    def set(self, key, data):
        """
        Store data in cache.

        Args:
            key: Cache key
            data: Data to cache
        """
        cache_path = self._get_cache_path(key)

        cache_entry = {
            'timestamp': time.time(),
            'data': data
        }

        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(cache_entry, f, ensure_ascii=False, indent=2)
        except IOError as e:
            print(f"Cache write error: {e}")

    def clear(self, key=None):
        """
        Clear cache.

        Args:
            key: Specific key to clear, or None to clear all
        """
        if key:
            cache_path = self._get_cache_path(key)
            if cache_path.exists():
                cache_path.unlink()
        else:
            # Clear all cache files
            for cache_file in self.cache_dir.glob('*.json'):
                cache_file.unlink()

    def is_expired(self, key):
        """Check if a cache entry is expired."""
        cache_path = self._get_cache_path(key)

        if not cache_path.exists():
            return True

        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                cache_entry = json.load(f)

            cached_time = cache_entry.get('timestamp', 0)
            return time.time() - cached_time > self.ttl

        except (json.JSONDecodeError, IOError):
            return True


def main():
    """CLI for cache manager."""
    import argparse

    parser = argparse.ArgumentParser(description="Cache manager")
    parser.add_argument("--get", help="Get cached data")
    parser.add_argument("--set", help="Set cache key")
    parser.add_argument("--clear", help="Clear cache key (or 'all')")
    parser.add_argument("--check", help="Check if cache is expired")

    args = parser.parse_args()

    cache = CacheManager()

    if args.get:
        data = cache.get(args.get)
        if data:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print("Cache miss or expired")
    elif args.set:
        sample_data = {"test": "data", "timestamp": time.time()}
        cache.set(args.set, sample_data)
        print(f"Cache set for key: {args.set}")
    elif args.clear:
        if args.clear.lower() == 'all':
            cache.clear()
            print("All cache cleared")
        else:
            cache.clear(args.clear)
            print(f"Cache cleared for key: {args.clear}")
    elif args.check:
        expired = cache.is_expired(args.check)
        print(f"Cache for '{args.check}' is {'expired' if expired else 'valid'}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
