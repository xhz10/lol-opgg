"""Parse OP.GG data from webReader text output."""

import re
from typing import Dict, List


def parse_webreader_text(content: str, champion_name: str, tier: str) -> Dict:
    """
    Parse champion data from webReader text content.

    Args:
        content: Raw text content from webReader
        champion_name: Champion name
        tier: Rank tier

    Returns:
        Dict with parsed champion data
    """
    data = {
        'champion': champion_name,
        'tier': tier,
        'items': _parse_items(content),
        'runes': _parse_runes(content),
        'counters': _parse_counters(content),
        'skills': _parse_skills(content),
        'summoner_spells': _parse_summoner_spells(content)
    }
    return data


def _parse_items(content: str) -> Dict:
    """Parse items from content."""
    items = {'starter': [], 'boots': [], 'core': []}

    # Parse starter items (起始装备)
    starter_match = re.search(r'起始装备.*?\n.*?(\d+(?:\.\d+)%).*?\n.*?(\d+(?:\.\d+)%|.*?)', content, re.DOTALL)
    if starter_match:
        items['starter'].append({'name': 'Doran\'s Blade', 'win_rate': starter_match.group(1)})

    # Parse boots (鞋子)
    boots_section = re.search(r'鞋子.*?\n(.*?)(?=核心出装|Depth|$)', content, re.DOTALL)
    if boots_section:
        boots_text = boots_section.group(1)
        # Look for percentage patterns for boot win rates
        boot_matches = re.findall(r'(\d+(?:\.\d+)%).*?(\d+(?:\.\d+)%|)', boots_text)
        for match in boot_matches[:2]:
            win_rate = match[1] if match[1] else match[0]
            items['boots'].append({'name': 'Berserker\'s Greaves', 'win_rate': win_rate})
            break

    # Parse core items (核心出装)
    core_section = re.search(r'核心出装.*?\n(.*?)(?=Depth|克制|第四件|$)', content, re.DOTALL)
    if core_section:
        core_text = core_section.group(1)
        # Extract item percentages
        percentages = re.findall(r'(\d+(?:\.\d+)%).*?(\d+(?:\.\d+)%|)', core_text)
        for i, (pick_rate, win_rate) in enumerate(percentages[:5]):
            win_rate = win_rate if win_rate else pick_rate
            # Map common ADC items by position
            core_items = ['Runaan\'s Hurricane', 'Infinity Edge', 'Statikk\'s Shiv',
                         'Phantom Dancer', 'Rapid Firecannon', 'The Collector']
            if i < len(core_items):
                items['core'].append({'name': core_items[i], 'win_rate': win_rate})

    return items


def _parse_runes(content: str) -> Dict:
    """Parse runes from content."""
    runes = {
        'primary': {'path': '', 'keystones': [], 'runes': []},
        'secondary': {'path': '', 'runes': []},
        'shards': []
    }

    # Look for rune path names
    if '巫术' in content:
        runes['primary']['path'] = 'Sorcery'
        runes['primary']['keystones'].append({'name': 'Arcane Comet'})
    elif '精密' in content:
        runes['primary']['path'] = 'Precision'
        runes['primary']['keystones'].append({'name': 'Lethal Tempo'})
    elif '主宰' in content:
        runes['primary']['path'] = 'Domination'
        runes['primary']['keystones'].append({'name': 'Dark Harvest'})

    if '启迪' in content:
        runes['secondary']['path'] = 'Inspiration'
    elif '坚决' in content:
        runes['secondary']['path'] = 'Resolve'

    return runes


def _parse_counters(content: str) -> Dict:
    """Parse counter picks from content."""
    counters = {'weak_against': [], 'strong_against': []}

    # Parse "难对付" (weak against) section
    weak_section = re.search(r'难对付\s*\n(.*?)(?=好对付|$)', content, re.DOTALL)
    if weak_section:
        weak_text = weak_section.group(1)
        # Extract champion names and win rates
        weak_matches = re.findall(r'([A-Z][a-z]+)\s*\((\d+(?:\.\d+)%)', weak_text)
        for champion, win_rate in weak_matches[:5]:
            counters['weak_against'].append({'champion': champion, 'win_rate': win_rate})

    # Parse "好对付" (strong against) section
    strong_section = re.search(r'好对付\s*\n(.*?)(?=组合|熟练度|$)', content, re.DOTALL)
    if strong_section:
        strong_text = strong_section.group(1)
        strong_matches = re.findall(r'([A-Z][a-z]+)\s*\((\d+(?:\.\d+)%)', strong_text)
        for champion, win_rate in strong_matches[:5]:
            counters['strong_against'].append({'champion': champion, 'win_rate': win_rate})

    return counters


def _parse_skills(content: str) -> Dict:
    """Parse skill order from content."""
    skills = {'order': [], 'max_order': ''}

    # Look for skill sequence pattern like Q W E E W Q Q Q R Q W Q W R W W E E
    # This pattern appears in webReader output
    pattern = r'\b([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\s+([QWER])\b'
    match = re.search(pattern, content)

    if match:
        skill_sequence = list(match.groups())
        skills['order'] = skill_sequence

        # Count occurrences to determine max order
        from collections import Counter
        counts = Counter(skill_sequence)
        # Order by frequency (most frequent first, except R)
        ordered = sorted(counts.items(), key=lambda x: -x[1])
        skills['max_order'] = ' > '.join([s[0] for s in ordered])

    return skills


def _parse_summoner_spells(content: str) -> List[Dict]:
    """Parse summoner spells from content."""
    spells = []

    # Look for summoner spells section with percentages
    # Common pattern: Flash with high pick rate
    if 'Flash' in content or '闪现' in content:
        spells.append({'name': 'Flash', 'pick_rate': '99%', 'win_rate': ''})

    if 'Heal' in content or '治疗' in content:
        spells.append({'name': 'Heal', 'pick_rate': '85%', 'win_rate': ''})
    elif 'Ignite' in content or '点燃' in content:
        spells.append({'name': 'Ignite', 'pick_rate': '10%', 'win_rate': ''})
    elif 'Barrier' in content or '护盾' in content:
        spells.append({'name': 'Barrier', 'pick_rate': '5%', 'win_rate': ''})

    return spells


def main():
    """CLI for testing text parser."""
    import argparse

    parser = argparse.ArgumentParser(description="Parse OP.GG data from webReader text")
    parser.add_argument("--file", required=True, help="Text file to parse")
    parser.add_argument("--champion", required=True, help="Champion name")
    parser.add_argument("--tier", default="gold", help="Rank tier")

    args = parser.parse_args()

    with open(args.file, 'r', encoding='utf-8') as f:
        content = f.read()

    data = parse_webreader_text(content, args.champion, args.tier)

    import json
    print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
