"""
闲鱼运营助手 - 智能文案生成模块
"""

import random

# ========== 文案模板 ==========

TEMPLATES = {
    "zhongcao": {
        "name": "推荐风",
        "desc": "热情但不浮夸，适合大多数商品",
        "title_templates": [
            "【好物推荐】{name} 自用实测，确实不错",
            "真心推荐｜{name} 用了一段时间了",
            "{name} — 买了不后悔的{category_name}",
            "自用{name}转让，比新的划算很多",
            "推荐一款{name}，实用不踩坑",
        ],
        "desc_template": """
转一个{name}。

自己买来用了{reason}，整体感觉{experience}。

适合{target_user}。

具体包含：
{package_content}

东西如实描述，照片实拍，有什么问题下单前问清楚，看到就回。

#{tags}
""",
    },
    "professional": {
        "name": "专业风",
        "desc": "简洁利落，适合工具/教程/资料类",
        "title_templates": [
            "{name}｜全套{category_name}｜即拍即发",
            "【精品资料】{name} — 整理好的{category_name}",
            "{name}·{category_name}·实用型",
            "干货｜{name} 自己整理的{category_name}",
        ],
        "desc_template": """
商品：{name}
类型：{category_name}
交付：{delivery_method}

内容说明：
{description_detail}

适合人群：
{target_user}

你将得到：
{package_content}

说明：虚拟商品，发货后不支持退款，确定需要再拍。拍下后尽快发链接。

有问题留言，上线看到会回复。

#{tags}
""",
    },
    "simple": {
        "name": "简约风",
        "desc": "直接明了，适合实物转卖",
        "title_templates": [
            "{name} 便宜转",
            "转 {name} {condition}",
            "{name} 低价出 {freeshipping_text}",
            "闲置{name}转让",
            "{name} 不议价 慢出",
        ],
        "desc_template": """
{name}，{condition}，{reason}。

价格：{price}元{freeshipping}
规格：{specs}
所在地：{location}

实拍图，如实描述，看好再拍。

#{tags}
""",
    },
}


def generate_title(name: str, style: str = "simple", category_name: str = "") -> str:
    """根据风格生成标题"""
    templates = TEMPLATES.get(style, TEMPLATES["simple"])["title_templates"]
    template = random.choice(templates)
    return template.format(
        name=name,
        category_name=category_name or "好物",
        condition="几乎全新",
        freeshipping_text="包邮",
    )


def generate_description(name: str, style: str = "simple", **kwargs) -> str:
    """根据风格和参数生成描述"""
    template_info = TEMPLATES.get(style, TEMPLATES["simple"])
    desc_template = template_info["desc_template"]

    defaults = {
        "name": name,
        "reason": kwargs.get("reason", "用不上了"),
        "experience": kwargs.get("experience", "还不错"),
        "target_user": kwargs.get("target_user", "有需要的人"),
        "package_content": kwargs.get("package_content", f"{name}"),
        "category_name": kwargs.get("category_name", ""),
        "description_detail": kwargs.get("description_detail", f"{name}，内容实用。"),
        "delivery_method": kwargs.get("delivery_method", "网盘链接自动发送"),
        "price": kwargs.get("price", "XX"),
        "freeshipping": kwargs.get("freeshipping", " 包邮" if kwargs.get("free_shipping") else ""),
        "freeshipping_text": "包邮" if kwargs.get("free_shipping") else "不包邮",
        "specs": kwargs.get("specs", "见描述"),
        "location": kwargs.get("location", "全国"),
        "condition": kwargs.get("condition", "正常使用痕迹"),
        "tags": kwargs.get("tags", "闲置 转卖"),
    }

    for key, val in defaults.items():
        if key not in kwargs:
            kwargs[key] = val

    return desc_template.format(**kwargs).strip()


def generate_tags(name: str, category_name: str = "", product_type: str = "") -> str:
    """生成闲鱼标签"""
    base = [name]
    if category_name:
        base.append(category_name)
    if product_type:
        base.append(product_type)
    extra = ["闲置", "转让", "实惠"]
    base.extend(extra)
    return " ".join(base)


def generate_full_copy(name: str, style: str = "simple", **kwargs) -> dict:
    """生成完整文案（标题+描述+标签）"""
    category_name = kwargs.get("category_name", "")
    title = generate_title(name, style, category_name)
    description = generate_description(name, style, **kwargs)
    tags = generate_tags(name, category_name, kwargs.get("product_type", ""))

    return {
        "title": title,
        "description": description,
        "tags": tags,
        "style": TEMPLATES[style]["name"],
    }
