"""
闲鱼运营助手 - 利润计算器模块
支持单平台计算 + 多平台比价
"""

# 各平台参考运费（默认值，用户可修改）
PLATFORM_INFO = {
    "pdd": {
        "name": "拼多多",
        "icon": "🛒",
        "default_shipping": 0,       # 多数包邮
        "default_other_cost": 0,
        "return_rate": 0.03,         # 退货率参考
        "tip": "拼多多多数商品包邮，价格低但需注意品质",
    },
    "1688": {
        "name": "1688",
        "icon": "🏭",
        "default_shipping": 5,        # 常不包邮
        "default_other_cost": 0,
        "return_rate": 0.02,
        "tip": "1688批发价最低，但通常不包邮，适合批量",
    },
    "taobao": {
        "name": "淘宝",
        "icon": "🛍️",
        "default_shipping": 0,
        "default_other_cost": 0,
        "return_rate": 0.04,
        "tip": "淘宝价格居中，售后相对有保障",
    },
}

# 闲鱼平台费率
XIANYU_FEE_RATE = 0.006  # 0.6%


def calculate_profit(purchase_price: float, selling_price: float,
                     shipping: float = 0, other_cost: float = 0) -> dict:
    """
    计算净利润

    参数:
        purchase_price: 进货价
        selling_price:  闲鱼售价
        shipping:       运费
        other_cost:     其他成本（包装等）

    返回:
        dict: 包含各项费用明细和净利润
    """
    platform_fee = round(selling_price * XIANYU_FEE_RATE, 2)
    total_cost = round(purchase_price + shipping + other_cost + platform_fee, 2)
    net_profit = round(selling_price - total_cost, 2)
    profit_rate = round(net_profit / selling_price * 100, 1) if selling_price > 0 else 0

    return {
        "selling_price": round(selling_price, 2),
        "purchase_price": round(purchase_price, 2),
        "shipping": round(shipping, 2),
        "other_cost": round(other_cost, 2),
        "platform_fee": platform_fee,
        "total_cost": total_cost,
        "net_profit": net_profit,
        "profit_rate": profit_rate,
        "is_profitable": net_profit > 0,
    }


def suggest_price(purchase_price: float, shipping: float = 0,
                  other_cost: float = 0, target_rate: float = 30) -> dict:
    """
    根据目标利润率反推建议售价

    参数:
        purchase_price: 进货价
        shipping:       运费
        other_cost:     其他成本
        target_rate:    目标利润率（%），默认30%

    返回:
        dict: 建议售价区间（保守/推荐/激进）
    """
    base_cost = purchase_price + shipping + other_cost

    # 保守价（利润率偏高）
    conservative_rate = min(target_rate + 10, 60) / 100
    conservative_price = round(base_cost / (1 - conservative_rate - XIANYU_FEE_RATE), 2)

    # 推荐价
    target_rate_decimal = target_rate / 100
    recommend_price = round(base_cost / (1 - target_rate_decimal - XIANYU_FEE_RATE), 2)

    # 激进价（薄利多销）
    aggressive_rate = max(target_rate - 15, 10) / 100
    aggressive_price = round(base_cost / (1 - aggressive_rate - XIANYU_FEE_RATE), 2)

    # 盈亏平衡价
    breakeven_price = round(base_cost / (1 - XIANYU_FEE_RATE), 2)

    return {
        "base_cost": round(base_cost, 2),
        "target_rate": target_rate,
        "conservative": {
            "price": conservative_price,
            "profit": round(conservative_price - base_cost - conservative_price * XIANYU_FEE_RATE, 2),
            "rate": conservative_rate * 100,
        },
        "recommend": {
            "price": recommend_price,
            "profit": round(recommend_price - base_cost - recommend_price * XIANYU_FEE_RATE, 2),
            "rate": target_rate,
        },
        "aggressive": {
            "price": aggressive_price,
            "profit": round(aggressive_price - base_cost - aggressive_price * XIANYU_FEE_RATE, 2),
            "rate": aggressive_rate * 100,
        },
        "breakeven_price": breakeven_price,
    }


def compare_platforms(product_name: str = "", purchase_prices: dict = None,
                      selling_price: float = None, shipping_overrides: dict = None,
                      target_rate: float = 30) -> dict:
    """
    多平台比价：同一个商品在拼多多/1688/淘宝分别进货的利润对比

    参数:
        product_name:      商品名称
        purchase_prices:   {"pdd": 10.5, "1688": 8.0, "taobao": 12.0}
        selling_price:     闲鱼售价（可选，不传则按建议价）
        shipping_overrides: {"pdd": 0, "1688": 5, "taobao": 0}
        target_rate:       目标利润率

    返回:
        dict: 各平台利润对比结果
    """
    if purchase_prices is None:
        purchase_prices = {}
    if shipping_overrides is None:
        shipping_overrides = {}

    results = []
    best_platform = None
    best_profit = -999999

    for plat_key, plat_info in PLATFORM_INFO.items():
        purchase = purchase_prices.get(plat_key)
        if purchase is None or purchase <= 0:
            # 该平台未填写进价，跳过
            results.append({
                "platform": plat_key,
                "platform_name": plat_info["name"],
                "platform_icon": plat_info["icon"],
                "purchase_price": None,
                "skipped": True,
                "tip": plat_info["tip"],
            })
            continue

        shipping = shipping_overrides.get(plat_key, plat_info["default_shipping"])

        if selling_price and selling_price > 0:
            # 用户指定了售价，直接算利润
            profit_result = calculate_profit(
                purchase_price=purchase,
                selling_price=selling_price,
                shipping=shipping,
            )
            suggest = None
        else:
            # 自动推荐售价
            suggest = suggest_price(
                purchase_price=purchase,
                shipping=shipping,
                target_rate=target_rate,
            )
            profit_result = calculate_profit(
                purchase_price=purchase,
                selling_price=suggest["recommend"]["price"],
                shipping=shipping,
            )

        entry = {
            "platform": plat_key,
            "platform_name": plat_info["name"],
            "platform_icon": plat_info["icon"],
            "purchase_price": purchase,
            "shipping": shipping,
            "profit": profit_result,
            "suggest": suggest,
            "skipped": False,
            "tip": plat_info["tip"],
        }
        results.append(entry)

        if profit_result["net_profit"] > best_profit:
            best_profit = profit_result["net_profit"]
            best_platform = plat_key

    return {
        "product_name": product_name,
        "selling_price": selling_price,
        "target_rate": target_rate,
        "platforms": results,
        "best_platform": best_platform,
        "best_profit": best_profit,
    }
