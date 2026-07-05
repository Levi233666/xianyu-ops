"""
闲鱼运营助手 - Flask 主应用
本地运营中台，半自动化辅助系统
"""

import json
import os
from flask import Flask, render_template, request, jsonify, g
from database import Database
from copywriter import generate_full_copy, TEMPLATES as COPY_TEMPLATES
from email_sender import send_delivery_email, test_email_connection
from profit_calc import calculate_profit, suggest_price, compare_platforms, PLATFORM_INFO, XIANYU_FEE_RATE
from price_scraper import fetch_single, fetch_all, PLATFORM_NAMES
from opportunity_finder import (
    find_opportunities, load_products_config, save_products_config,
    add_product_to_monitor, remove_product_from_monitor,
)
import config

app = Flask(__name__)
app.config["SECRET_KEY"] = "xianyu-ops-secret-key-2024"


def get_db():
    if "db" not in g:
        g.db = Database(config.DATABASE_PATH)
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ==================== 页面路由 ====================

@app.route("/")
def index():
    return render_template("index.html")


# ==================== 商品 API ====================

@app.route("/api/products", methods=["GET"])
def list_products():
    db = get_db()
    category = request.args.get("category")
    status = request.args.get("status")
    products = db.get_all_products(category=category, status=status)
    return jsonify(products)


@app.route("/api/products/<int:pid>", methods=["GET"])
def get_product(pid):
    db = get_db()
    product = db.get_product(pid)
    if not product:
        return jsonify({"error": "商品不存在"}), 404
    return jsonify(product)


@app.route("/api/products", methods=["POST"])
def create_product():
    db = get_db()
    data = request.get_json()
    required = ["name", "price", "category"]
    for field in required:
        if not data.get(field):
            return jsonify({"error": f"缺少必填字段: {field}"}), 400

    product_data = {
        "name": data["name"],
        "description": data.get("description", ""),
        "price": float(data["price"]),
        "cost_price": float(data.get("cost_price", 0)),
        "category": data["category"],
        "product_type": data.get("product_type", ""),
        "tags": json.dumps(data.get("tags", []), ensure_ascii=False) if isinstance(data.get("tags"), list) else data.get("tags", "[]"),
        "storage_link": data.get("storage_link", ""),
        "image_paths": json.dumps(data.get("image_paths", []), ensure_ascii=False) if isinstance(data.get("image_paths"), list) else data.get("image_paths", "[]"),
    }
    pid = db.add_product(product_data)
    return jsonify({"id": pid, "msg": "商品添加成功"}), 201


@app.route("/api/products/<int:pid>", methods=["PUT"])
def update_product(pid):
    db = get_db()
    existing = db.get_product(pid)
    if not existing:
        return jsonify({"error": "商品不存在"}), 404

    data = request.get_json()
    updated = {
        "name": data.get("name", existing["name"]),
        "description": data.get("description", existing["description"]),
        "price": float(data.get("price", existing["price"])),
        "cost_price": float(data.get("cost_price", existing["cost_price"])),
        "category": data.get("category", existing["category"]),
        "product_type": data.get("product_type", existing["product_type"]),
        "status": data.get("status", existing["status"]),
        "tags": json.dumps(data["tags"], ensure_ascii=False) if isinstance(data.get("tags"), list) else data.get("tags", existing["tags"]),
        "storage_link": data.get("storage_link", existing["storage_link"]),
        "image_paths": json.dumps(data["image_paths"], ensure_ascii=False) if isinstance(data.get("image_paths"), list) else data.get("image_paths", existing["image_paths"]),
    }
    db.update_product(pid, updated)
    return jsonify({"msg": "商品更新成功"})


@app.route("/api/products/<int:pid>", methods=["DELETE"])
def delete_product(pid):
    db = get_db()
    db.delete_product(pid)
    return jsonify({"msg": "商品已删除"})


# ==================== 订单 API ====================

@app.route("/api/orders", methods=["GET"])
def list_orders():
    db = get_db()
    status = request.args.get("status")
    limit = request.args.get("limit", 100, type=int)
    orders = db.get_all_orders(status=status, limit=limit)
    return jsonify(orders)


@app.route("/api/orders/<int:oid>", methods=["GET"])
def get_order(oid):
    db = get_db()
    order = db.get_order(oid)
    if not order:
        return jsonify({"error": "订单不存在"}), 404
    return jsonify(order)


@app.route("/api/orders", methods=["POST"])
def create_order():
    db = get_db()
    data = request.get_json()
    required = ["product_name", "sale_price"]
    for field in required:
        if not data.get(field):
            return jsonify({"error": f"缺少必填字段: {field}"}), 400

    order_data = {
        "product_id": data.get("product_id", 0),
        "product_name": data["product_name"],
        "buyer_name": data.get("buyer_name", ""),
        "buyer_contact": data.get("buyer_contact", ""),
        "sale_price": float(data["sale_price"]),
        "cost_price": float(data.get("cost_price", 0)),
        "shipping_fee": float(data.get("shipping_fee", 0)),
        "platform_fee": float(data.get("platform_fee", 0)),
        "status": data.get("status", "pending"),
        "tracking_info": data.get("tracking_info", ""),
        "notes": data.get("notes", ""),
        "is_virtual": int(data.get("is_virtual", 1)),
    }
    oid = db.add_order(order_data)

    # 更新商品销量
    if order_data["product_id"]:
        db.increment_sales(order_data["product_id"])

    return jsonify({"id": oid, "msg": "订单创建成功"}), 201


@app.route("/api/orders/<int:oid>", methods=["PUT"])
def update_order(oid):
    db = get_db()
    existing = db.get_order(oid)
    if not existing:
        return jsonify({"error": "订单不存在"}), 404

    data = request.get_json()
    updated = {
        "product_id": data.get("product_id", existing["product_id"]),
        "product_name": data.get("product_name", existing["product_name"]),
        "buyer_name": data.get("buyer_name", existing["buyer_name"]),
        "buyer_contact": data.get("buyer_contact", existing["buyer_contact"]),
        "sale_price": float(data.get("sale_price", existing["sale_price"])),
        "cost_price": float(data.get("cost_price", existing["cost_price"])),
        "shipping_fee": float(data.get("shipping_fee", existing["shipping_fee"])),
        "platform_fee": float(data.get("platform_fee", existing["platform_fee"])),
        "status": data.get("status", existing["status"]),
        "tracking_info": data.get("tracking_info", existing["tracking_info"]),
        "notes": data.get("notes", existing["notes"]),
        "email_sent": int(data.get("email_sent", existing["email_sent"])),
    }
    db.update_order(oid, updated)
    return jsonify({"msg": "订单更新成功"})


@app.route("/api/orders/<int:oid>", methods=["DELETE"])
def delete_order(oid):
    db = get_db()
    db.delete_order(oid)
    return jsonify({"msg": "订单已删除"})


@app.route("/api/orders/<int:oid>/send-email", methods=["POST"])
def send_order_email(oid):
    """发送虚拟商品发货邮件"""
    db = get_db()
    order = db.get_order(oid)
    if not order:
        return jsonify({"error": "订单不存在"}), 404

    if not order["is_virtual"]:
        return jsonify({"error": "该订单不是虚拟商品订单"}), 400

    email_settings = db.get_email_settings()
    if not email_settings.get("is_active"):
        return jsonify({"error": "邮件服务未启用，请先在设置中配置邮箱"}), 400

    # 获取商品的网盘链接
    storage_link = ""
    if order["product_id"]:
        product = db.get_product(order["product_id"])
        if product:
            storage_link = product.get("storage_link", "")
    if not storage_link:
        storage_link = "（请联系卖家获取下载链接）"

    buyer_email = order.get("buyer_contact", "")
    buyer_name = order.get("buyer_name", "买家")

    success, msg = send_delivery_email(
        email_settings, buyer_email, buyer_name,
        order["product_name"], storage_link, oid
    )

    if success:
        # 更新订单状态
        updated = dict(order)
        updated["email_sent"] = 1
        updated["status"] = "shipped"
        db.update_order(oid, updated)

    return jsonify({"success": success, "msg": msg})


# ==================== 消息模板 API ====================

@app.route("/api/templates", methods=["GET"])
def list_templates():
    db = get_db()
    category = request.args.get("category")
    templates = db.get_all_templates(category=category)
    return jsonify(templates)


@app.route("/api/templates", methods=["POST"])
def create_template():
    db = get_db()
    data = request.get_json()
    if not data.get("name") or not data.get("reply_content"):
        return jsonify({"error": "模板名称和回复内容不能为空"}), 400

    db.add_template(data)
    return jsonify({"msg": "模板添加成功"}), 201


@app.route("/api/templates/<int:tid>", methods=["PUT"])
def update_template(tid):
    db = get_db()
    data = request.get_json()
    db.update_template(tid, data)
    return jsonify({"msg": "模板更新成功"})


@app.route("/api/templates/<int:tid>", methods=["DELETE"])
def delete_template(tid):
    db = get_db()
    db.delete_template(tid)
    return jsonify({"msg": "模板已删除"})


@app.route("/api/templates/<int:tid>/use", methods=["POST"])
def use_template(tid):
    """记录模板使用次数"""
    db = get_db()
    db.increment_template_usage(tid)
    return jsonify({"msg": "ok"})


# ==================== 文案生成 API ====================

@app.route("/api/copywriter/styles", methods=["GET"])
def copy_styles():
    """获取可用文案风格列表"""
    styles = {k: {"name": v["name"], "desc": v["desc"]} for k, v in COPY_TEMPLATES.items()}
    return jsonify(styles)


@app.route("/api/copywriter/generate", methods=["POST"])
def generate_copy():
    """生成闲鱼文案"""
    data = request.get_json()
    name = data.get("name", "")
    if not name:
        return jsonify({"error": "商品名称不能为空"}), 400

    style = data.get("style", "simple")
    if style not in COPY_TEMPLATES:
        style = "simple"

    result = generate_full_copy(
        name=name,
        style=style,
        category_name=data.get("category_name", ""),
        product_type=data.get("product_type", ""),
        reason=data.get("reason", ""),
        experience=data.get("experience", ""),
        target_user=data.get("target_user", ""),
        package_content=data.get("package_content", ""),
        description_detail=data.get("description_detail", ""),
        delivery_method=data.get("delivery_method", ""),
        price=data.get("price", ""),
        free_shipping=data.get("free_shipping", False),
        specs=data.get("specs", ""),
        location=data.get("location", ""),
        condition=data.get("condition", ""),
        tags=data.get("tags", ""),
    )
    return jsonify(result)


# ==================== 邮件设置 API ====================

@app.route("/api/email-settings", methods=["GET"])
def get_email_settings():
    db = get_db()
    settings = db.get_email_settings()
    return jsonify(settings)


@app.route("/api/email-settings", methods=["PUT"])
def update_email_settings():
    db = get_db()
    data = request.get_json()
    db.update_email_settings(data)
    return jsonify({"msg": "邮件设置已保存"})


@app.route("/api/email-settings/test", methods=["POST"])
def test_email():
    """测试邮件连接"""
    data = request.get_json()
    success, msg = test_email_connection(data)
    return jsonify({"success": success, "msg": msg})


# ==================== 数据统计 API ====================

@app.route("/api/stats", methods=["GET"])
def get_stats():
    db = get_db()
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    stats = db.get_stats(start_date, end_date)
    stats["recent_orders"] = db.get_recent_orders(10)
    stats["top_products"] = db.get_top_products(10)
    return jsonify(stats)


# ==================== 利润计算 API ====================

@app.route("/api/profit/calculate", methods=["POST"])
def calc_profit():
    """计算单条利润"""
    data = request.get_json()
    purchase_price = float(data.get("purchase_price", 0))
    selling_price = float(data.get("selling_price", 0))
    shipping = float(data.get("shipping", 0))
    other_cost = float(data.get("other_cost", 0))

    if purchase_price <= 0:
        return jsonify({"error": "进货价必须大于0"}), 400

    result = calculate_profit(
        purchase_price=purchase_price,
        selling_price=selling_price,
        shipping=shipping,
        other_cost=other_cost,
    )
    return jsonify(result)


@app.route("/api/profit/suggest", methods=["POST"])
def suggest_selling_price():
    """根据进货价反推建议售价"""
    data = request.get_json()
    purchase_price = float(data.get("purchase_price", 0))
    shipping = float(data.get("shipping", 0))
    other_cost = float(data.get("other_cost", 0))
    target_rate = float(data.get("target_rate", 30))

    if purchase_price <= 0:
        return jsonify({"error": "进货价必须大于0"}), 400

    result = suggest_price(
        purchase_price=purchase_price,
        shipping=shipping,
        other_cost=other_cost,
        target_rate=target_rate,
    )
    return jsonify(result)


@app.route("/api/profit/compare", methods=["POST"])
def compare_platform_profit():
    """多平台比价"""
    data = request.get_json()
    product_name = data.get("product_name", "")
    purchase_prices = data.get("purchase_prices", {})
    selling_price = data.get("selling_price")
    shipping_overrides = data.get("shipping_overrides", {})
    target_rate = float(data.get("target_rate", 30))

    if selling_price is not None:
        selling_price = float(selling_price)

    result = compare_platforms(
        product_name=product_name,
        purchase_prices=purchase_prices,
        selling_price=selling_price,
        shipping_overrides=shipping_overrides,
        target_rate=target_rate,
    )
    return jsonify(result)


@app.route("/api/profit/platforms", methods=["GET"])
def get_platforms():
    """获取可用比价平台列表"""
    return jsonify(PLATFORM_INFO)


# ==================== 价格抓取 API ====================

@app.route("/api/scrape/status", methods=["GET"])
def scrape_status():
    """获取抓取状态和上次结果摘要"""
    db = get_db()
    meta = db.get_scrape_meta()
    latest = db.get_latest_prices()
    return jsonify({
        "meta": meta,
        "latest_prices": latest,
        "platforms": PLATFORM_NAMES,
    })


@app.route("/api/scrape/run", methods=["POST"])
def run_scrape():
    """执行一次全量抓取（默认使用缓存参考价，实时抓取需要传live=true）"""
    data = request.get_json() or {}
    platforms = data.get("platforms", ["1688", "pdd"])
    max_items = data.get("max_items", None)
    use_live = data.get("live", False)  # 实时抓取默认关闭（平台反爬太严）

    try:
        result = find_opportunities(platforms=platforms, max_items=max_items, use_cache=not use_live)
        db = get_db()
        if result["opportunities"]:
            db.save_prices_batch(result["opportunities"])
        return jsonify(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e), "opportunities": [], "total_checked": 0}), 500


@app.route("/api/scrape/single", methods=["POST"])
def scrape_single():
    """抓取单个商品价格（优先实时，失败则用缓存）"""
    data = request.get_json()
    keyword = data.get("keyword", "")
    platforms = data.get("platforms", ["1688", "pdd"])
    if not keyword:
        return jsonify({"error": "关键词不能为空"}), 400

    # 先检查是否有缓存价格
    products = load_products_config()
    cached = None
    for p in products:
        if p["name"] in keyword or keyword in p["name"]:
            cached = p.get("ref_prices", {})
            break

    # 尝试实时抓取
    result = None
    try:
        result = fetch_all(keyword, platforms)
        if result.get("best_price"):
            return jsonify(result)
    except Exception:
        pass

    # 降级到缓存
    if cached:
        result = fetch_all_cached(keyword, cached)
    elif result is None:
        result = {"keyword": keyword, "platforms": [], "best_price": None, "source": "none", "error": "抓取失败且无缓存"}

    return jsonify(result)


@app.route("/api/scrape/products", methods=["GET"])
def get_monitored_products():
    """获取监控商品清单"""
    products = load_products_config()
    return jsonify(products)


@app.route("/api/scrape/products", methods=["POST"])
def add_monitored_product():
    """添加监控商品"""
    data = request.get_json()
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "商品名不能为空"}), 400
    success = add_product_to_monitor(
        name=name,
        keywords=data.get("keywords", name),
        category=data.get("category", "自定义"),
        min_profit=int(data.get("min_profit", 5)),
    )
    if success:
        save_products_config(load_products_config())  # persist
        return jsonify({"msg": "已添加到监控清单"})
    return jsonify({"error": "该商品已存在"}), 409


@app.route("/api/scrape/products/<name>", methods=["DELETE"])
def remove_monitored_product(name):
    """移除监控商品"""
    remove_product_from_monitor(name)
    return jsonify({"msg": "已移除"})


# ==================== 启动入口 ====================

if __name__ == "__main__":
    print("=" * 50)
    print("  [Xianyu] 闲鱼运营助手 v1.0")
    print(f"  数据库: {config.DATABASE_PATH}")
    print("  访问地址: http://127.0.0.1:5000")
    print("=" * 50)
    app.run(debug=True, host="127.0.0.1", port=5000)
