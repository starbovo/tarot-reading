#!/usr/bin/env python3
"""Tarot card draw — shuffle and deal cards for a spread."""
import json
import random
import sys

# Card IDs and names
MAJOR_ARCANA = [
    (0, "愚者", "The Fool"),
    (1, "魔术师", "The Magician"),
    (2, "女祭司", "The High Priestess"),
    (3, "皇后", "The Empress"),
    (4, "皇帝", "The Emperor"),
    (5, "教皇", "The Hierophant"),
    (6, "恋人", "The Lovers"),
    (7, "战车", "The Chariot"),
    (8, "力量", "Strength"),
    (9, "隐者", "The Hermit"),
    (10, "命运之轮", "Wheel of Fortune"),
    (11, "正义", "Justice"),
    (12, "倒吊人", "The Hanged Man"),
    (13, "死神", "Death"),
    (14, "节制", "Temperance"),
    (15, "恶魔", "The Devil"),
    (16, "高塔", "The Tower"),
    (17, "星星", "The Star"),
    (18, "月亮", "The Moon"),
    (19, "太阳", "The Sun"),
    (20, "审判", "Judgement"),
    (21, "世界", "The World"),
]

MINOR_ARCANA = {
    "权杖": {"letter": "w", "names": ["权杖王牌", "权杖二", "权杖三", "权杖四", "权杖五", "权杖六", "权杖七", "权杖八", "权杖九", "权杖十", "权杖侍从", "权杖骑士", "权杖王后", "权杖国王"]},
    "圣杯": {"letter": "c", "names": ["圣杯王牌", "圣杯二", "圣杯三", "圣杯四", "圣杯五", "圣杯六", "圣杯七", "圣杯八", "圣杯九", "圣杯十", "圣杯侍从", "圣杯骑士", "圣杯王后", "圣杯国王"]},
    "宝剑": {"letter": "s", "names": ["宝剑王牌", "宝剑二", "宝剑三", "宝剑四", "宝剑五", "宝剑六", "宝剑七", "宝剑八", "宝剑九", "宝剑十", "宝剑侍从", "宝剑骑士", "宝剑王后", "宝剑国王"]},
    "星币": {"letter": "p", "names": ["星币王牌", "星币二", "星币三", "星币四", "星币五", "星币六", "星币七", "星币八", "星币九", "星币十", "星币侍从", "星币骑士", "星币王后", "星币国王"]},
}

SPREAD_POSITIONS = {
    "single": [("你的问题", "这张牌代表当前状况的核心")],
    "three": [
        ("过去", "影响当前状况的过去因素"),
        ("现在", "当前所处的位置和挑战"),
        ("未来", "事态发展的可能方向"),
    ],
    "celtic-cross": [
        ("核心", "当前状况的核心"),
        ("阻碍", "横在面前的障碍或挑战"),
        ("根源", "问题的深层根源，可能是潜意识层面的"),
        ("过去", "影响此事不久前的过去因素"),
        ("目标", "可能达到的最佳结果"),
        ("近未来", "不久的将来会发生的事件"),
        ("自我", "你在此事中的态度和位置"),
        ("环境", "外部环境和他人的影响"),
        ("希望与恐惧", "你的希望和恐惧如何交织影响此事"),
        ("结果", "综合所有因素后可能的结果"),
    ],
}


def draw(spread: str, allow_reversed: bool = True) -> dict:
    positions = SPREAD_POSITIONS.get(spread, SPREAD_POSITIONS["single"])
    count = len(positions)

    # Build full deck with image URL paths (served by server.py /assets/cards/)
    assets_url = "/assets/cards"
    deck = []
    for num, name_cn, name_en in MAJOR_ARCANA:
        deck.append({"id": f"MA-{num:02d}", "name_cn": name_cn, "name_en": name_en,
                     "arcana": "major", "number": num,
                     "image": f"{assets_url}/m{num:02d}.jpg"})
    for suit, data in MINOR_ARCANA.items():
        letter = data["letter"]
        for i, name in enumerate(data["names"]):
            deck.append({"id": f"MI-{suit}-{i:02d}", "name_cn": name,
                         "name_en": f"{name}", "arcana": "minor",
                         "suit": suit, "number": i + 1,
                         "image": f"{assets_url}/{letter}{i+1:02d}.jpg"})

    # Shuffle
    rng = random.SystemRandom()
    rng.shuffle(deck)

    # Deal
    drawn = []
    for i, (pos_name, pos_desc) in enumerate(positions):
        card = deck[i]
        is_reversed = allow_reversed and rng.random() < 0.5
        drawn.append({
            "position_index": i + 1,
            "position_name": pos_name,
            "position_desc": pos_desc,
            "card_id": card["id"],
            "card_name_cn": card["name_cn"],
            "card_name_en": card["name_en"],
            "arcana": card["arcana"],
            "image": card.get("image", ""),
            "is_reversed": is_reversed,
            "orientation": "逆位" if is_reversed else "正位",
        })

    return {"spread": spread, "allow_reversed": allow_reversed, "cards": drawn}


if __name__ == "__main__":
    spread = sys.argv[1] if len(sys.argv) > 1 else "three"
    reversed_flag = sys.argv[2] if len(sys.argv) > 2 else "yes"

    if spread not in SPREAD_POSITIONS:
        print(f"Unknown spread: {spread}. Use: {list(SPREAD_POSITIONS.keys())}")
        sys.exit(1)

    result = draw(spread, reversed_flag != "noreverse")
    print(json.dumps(result, ensure_ascii=False, indent=2))
