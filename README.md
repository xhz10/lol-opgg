# lol-opgg

OP.GG 英雄联盟数据查询工具（Claude Code Skill）

## 功能

- 查询英雄出装推荐（起始装备、核心装备、鞋子）
- 查询符文搭配
- 查询召唤师技能
- 支持多个段位（黄金、铂金、钻石等）
- 中文英雄名称自动转换为英文
- 数据缓存（1小时有效）

## 使用方法

在 Claude Code 中直接用自然语言查询：

```
"薇恩出什么"
"vayne 铂金符文"
"ezreal 对线亚索"
"jinx 黄金出装"
```

## 段位参数

| 中文 | 英文参数 |
|------|----------|
| 黄金 | gold |
| 铂金+ | platinum_plus |
| 钻石+ | diamond_plus |
| 翡翠+ | emerald_plus |
| 大师+ | master_plus |

## 输出示例

```
=== Vayne Build Guide ===
Tier: platinum_plus

起始装备:
  Doran's Blade (96.14%)

鞋子:
  Berserker's Greaves (92.46%)

核心装备:
  Kraken Slayer (19.87%)
  Runaan's Hurricane (56.9%)
  Infinity Edge (6.7%)

符文:
  主系: Precision (征服者)
  副系: Resolve

召唤师技能: Flash, Heal
```

## 内部实现

- `scripts/run.py` - 自动管理虚拟环境
- `scripts/opgg_playwright_scraper.py` - Playwright 浏览器爬虫
- `scripts/champion_mapper.py` - 中英文英雄名映射
- `scripts/cache_manager.py` - 1小时缓存
