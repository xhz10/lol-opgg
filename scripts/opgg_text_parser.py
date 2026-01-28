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

    # Item name mapping (Chinese to English)
    item_mapping = {
        '多兰之刃': 'Dorans Blade',
        '多兰之盾': 'Dorans Shield',
        '多兰之戒': 'Dorans Ring',
        '狂战士胫甲': 'Berserkers Greaves',
        '水银之靴': 'Mercurys Treads',
        '铁板靴': 'Plated Steelcaps',
        '三速鞋': 'Ionian Boots',
        '海妖杀手': 'Kraken Slayer',
        '不朽盾弓': 'Immortal Shieldbow',
        '破败王者之刃': 'Blade of the Ruined King',
        '幻影之舞': 'Phantom Dancer',
        '无尽之刃': 'Infinity Edge',
        '疾射火炮': 'Rapid Firecannon',
        '卢安娜的飓风': 'Runaans Hurricane',
        '吸蓝刀': 'Essence Reaver',
        '死亡之舞': 'Deaths Dance',
        '守护天使': 'Guardian Angel',
        '日炎圣盾': 'Sunfire Cape',
        '深渊面具': 'Abyssal Mask',
        '兰德里之折磨': 'Liandrys Torment',
        '兰德里的折磨': 'Liandrys Torment',
        '荆棘之甲': 'Thornmail',
        '振奋盔甲': 'Spirit Visage',
        '狂徒铠甲': 'Warmogs Armor',
        '石像鬼石板甲': 'Gargoyle Stoneplate',
        '千变者贾修': 'Hullbreaker',
        '泰坦愤怒': 'Titans Resolve',
        '霜火护手': 'Frostfire Gauntlet',
        '涡轮炼金罐': 'Turbo Chemtank',
        '神圣分离者': 'Divine Sunderer',
        '三相之力': 'Trinity Force',
        '渴血战斧': 'Goredrinker',
        '黑色切割者': 'Black Cleaver',
        '血手': 'Steraks Gage',
        '收集者': 'The Collector',
        '赛瑞尔达的怨恨': 'Serelydas',
        '多米尼克领主的致意': 'Lord Dominiks Regards',
        '凡性的提醒': 'Lord Dominiks Regards',
        '鬼索的狂暴之刃': 'Guinsoos Rageblade',
        '智慧末刃': 'Wits End',
        '饮血剑': 'Bloodthirster',
        '玛莫提乌斯之噬': 'Maw of Malmortius',
        '复活甲': 'Guardian Angel',
        '复活': 'Guardian Angel'
    }

    # Parse starter items (起始装备)
    starter_match = re.search(r'起始装备.*?\n.*?(\d+(?:\.\d+)%).*?\n.*?(\d+(?:\.\d+)%|.*?)', content, re.DOTALL)
    if starter_match:
        # Try to find starter item name
        starter_name = 'Unknown Starter'
        for cn_name, en_name in item_mapping.items():
            if cn_name in content[:content.find('起始装备') + 100] if '起始装备' in content else False:
                pass
        items['starter'].append({'name': 'Unknown Starter', 'win_rate': starter_match.group(1)})

    # Parse boots (鞋子)
    boots_section = re.search(r'鞋子.*?\n(.*?)(?=核心出装|Depth|$)', content, re.DOTALL)
    if boots_section:
        boots_text = boots_section.group(1)
        boot_matches = re.findall(r'(\d+(?:\.\d+)%).*?(\d+(?:\.\d+)%|)', boots_text)
        for match in boot_matches[:2]:
            win_rate = match[1] if match[1] else match[0]
            # Try to find actual boot name
            boot_name = 'Unknown Boots'
            for cn_name, en_name in item_mapping.items():
                if '靴' in cn_name or 'Greaves' in en_name or 'Treads' in en_name or 'Boots' in en_name:
                    if cn_name in boots_text or en_name in boots_text:
                        boot_name = en_name
                        break
            items['boots'].append({'name': boot_name, 'win_rate': win_rate})
            break

    # Parse core items (核心出装)
    core_section = re.search(r'核心出装.*?\n(.*?)(?=Depth|克制|第四件|$)', content, re.DOTALL)
    if core_section:
        core_text = core_section.group(1)
        percentages = re.findall(r'(\d+(?:\.\d+)%).*?(\d+(?:\.\d+)%|)', core_text)
        found_items = []
        for cn_name, en_name in item_mapping.items():
            if cn_name in core_text:
                # Find the rate for this item
                pos = core_text.find(cn_name)
                nearby = core_text[max(0, pos-50):min(len(core_text), pos+100)]
                rate_match = re.search(r'(\d+(?:\.\d+))%', nearby)
                rate = rate_match.group(1) + '%' if rate_match else ''
                found_items.append({'name': en_name, 'win_rate': rate})
        # Add items with rates
        for i, item in enumerate(found_items[:5]):
            if i < len(percentages):
                if not item['win_rate']:
                    item['win_rate'] = percentages[i][1] if percentages[i][1] else percentages[i][0]
            items['core'].append(item)

    return items


def _parse_runes(content: str) -> Dict:
    """Parse runes from content."""
    runes = {
        'primary': {'path': '', 'keystones': [], 'runes': []},
        'secondary': {'path': '', 'runes': []},
        'shards': []
    }

    # Rune path mapping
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

    # Look for rune path names
    for cn_path, en_path in path_mapping.items():
        if cn_path in content:
            runes['primary']['path'] = en_path
            # Try to find actual keystone
            found_keystone = False
            for cn_keystone, en_keystone in keystone_mapping.get(cn_path, {}).items():
                if cn_keystone in content:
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
        if cn_path in content and en_path != runes['primary']['path']:
            runes['secondary']['path'] = en_path
            break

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

    # Spell name mapping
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

    # Look for spell names in content
    found_spells = set()
    for cn_spell, en_spell in spell_mapping.items():
        if cn_spell in content and en_spell not in found_spells:
            # Try to find pick rate
            rate_match = re.search(rf'{re.escape(cn_spell)}.*?(\d+(?:\.\d+))\s*%', content)
            pick_rate = rate_match.group(1) + '%' if rate_match else ''
            spells.append({'name': en_spell, 'pick_rate': pick_rate, 'win_rate': ''})
            found_spells.add(en_spell)
            if len(spells) >= 2:
                break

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
