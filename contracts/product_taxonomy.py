"""Business-maintained product choices and model keyword matches."""

import re


CATEGORY_SUBCATEGORIES = {
    "自营仪表": ["便携仪表", "固定仪表"],
    "自营分析仪": ["便携分析仪", "固定分析仪"],
    "回收车": ["小型回收车", "中型回收车", "大型回收车", "新型绝缘气体设备", "气体再生回收车"],
    "传感器": ["氢气传感器", "六氟化硫传感器"],
    "配件/辅助设备": ["管子与接头", "抽真空装置", "小型充气/抽真空推车", "储罐"],
    "氢气设备": ["氢气设备"],
    "外购": ["便携仪表", "固定仪表", "便携分析仪", "固定分析仪"],
    "其他": ["其他"],
}

MODEL_KEYWORDS = {
    "便携仪表": ["PGAS"],
    "固定仪表": ["TGAS"],
    "便携分析仪": ["RA", "ZA"],
    "小型回收车": ["051"],
    "中型回收车": ["151"],
    "大型回收车": ["391"],
    "气体再生回收车": ["300"],
}


def match_model(model):
    text = (model or "").upper()
    matches = []
    for subcategory, keywords in MODEL_KEYWORDS.items():
        for keyword in keywords:
            pattern = rf"(?<![A-Z]){re.escape(keyword)}" if keyword.isalpha() and len(keyword) <= 2 else re.escape(keyword)
            if re.search(pattern, text):
                matches.append(subcategory)
                break
    return matches[0] if len(matches) == 1 else None


def category_for(subcategory, current=""):
    owners = [category for category, values in CATEGORY_SUBCATEGORIES.items() if subcategory in values]
    if current in owners:
        return current
    return owners[0] if len(owners) == 1 else None
