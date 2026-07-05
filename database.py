"""
闲鱼运营助手 - 数据库模块
使用SQLite存储所有数据
"""

import sqlite3
import os
from datetime import datetime


class Database:
    def __init__(self, db_path="xianyu_ops.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._init_tables()

    def _init_tables(self):
        cursor = self.conn.cursor()

        # 商品表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                price REAL NOT NULL DEFAULT 0,
                cost_price REAL DEFAULT 0,
                category TEXT NOT NULL DEFAULT 'virtual',
                product_type TEXT DEFAULT '',
                status TEXT DEFAULT 'active',
                tags TEXT DEFAULT '[]',
                storage_link TEXT DEFAULT '',
                image_paths TEXT DEFAULT '[]',
                sales_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 订单表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                product_name TEXT DEFAULT '',
                buyer_name TEXT DEFAULT '',
                buyer_contact TEXT DEFAULT '',
                sale_price REAL NOT NULL DEFAULT 0,
                cost_price REAL DEFAULT 0,
                shipping_fee REAL DEFAULT 0,
                platform_fee REAL DEFAULT 0,
                net_profit REAL DEFAULT 0,
                status TEXT DEFAULT 'pending',
                tracking_info TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_virtual INTEGER DEFAULT 1,
                email_sent INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)

        # 消息模板表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS message_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT DEFAULT '通用',
                trigger_keywords TEXT DEFAULT '',
                reply_content TEXT NOT NULL,
                usage_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 邮件配置表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS email_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                smtp_server TEXT DEFAULT 'smtp.qq.com',
                smtp_port INTEGER DEFAULT 465,
                email_address TEXT DEFAULT '',
                email_password TEXT DEFAULT '',
                sender_name TEXT DEFAULT '闲鱼小店',
                is_active INTEGER DEFAULT 0
            )
        """)

        cursor.execute("INSERT OR IGNORE INTO email_settings (id) VALUES (1)")

        # 操作日志表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS operation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                detail TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 价格历史表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL,
                platform TEXT NOT NULL,
                price REAL NOT NULL,
                shipping REAL DEFAULT 0,
                listing_title TEXT DEFAULT '',
                listing_url TEXT DEFAULT '',
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 最近抓取时间表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scrape_meta (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                last_fetch_at TIMESTAMP,
                total_fetched INTEGER DEFAULT 0,
                last_status TEXT DEFAULT ''
            )
        """)
        cursor.execute("INSERT OR IGNORE INTO scrape_meta (id) VALUES (1)")

        # 插入默认消息模板（仅在表为空时）
        count = cursor.execute("SELECT COUNT(*) FROM message_templates").fetchone()[0]
        if count == 0:
            default_templates = [
                ("砍价回复", "砍价", "砍价,便宜,优惠,最低", "亲，这个价格已经是实价了哦~ 东西品质很好的，您可以看看其他同款的价格对比一下"),
                ("问细节", "商品咨询", "还有吗,什么成色,用了多久", "您好，商品还在的。具体详情可以看描述和图片哈，有什么不清楚的随时问我~"),
                ("要加微信", "防引流", "微信,vx,加我,线下", "不好意思，平台规定不能留联系方式哦，我们就在闲鱼上沟通和交易吧，安全有保障~"),
                ("是否正品", "品质保证", "正品,真的吗,是不是假的", "亲放心，如实描述，支持任何形式的验货。不正包退~"),
                ("发货时间", "物流", "什么时候发货,几天到,包邮", "一般当天拍下当天发货哦，快递2-4天到。满额包邮的哈~"),
                ("售后问题", "售后", "退款,退货,有问题,坏了", "亲先别急，有什么问题您跟我说，一定会给您妥善处理的。如果是我们的问题，该退就退，不推脱~"),
                ("下单感谢", "成交", "已拍,拍了,付款了", "感谢亲的信任！会尽快安排发货，收到后有任何问题随时联系我~"),
            ]
            cursor.executemany(
                "INSERT INTO message_templates (name, category, trigger_keywords, reply_content) VALUES (?, ?, ?, ?)",
                default_templates,
            )

        self.conn.commit()

    # ========== 商品 CRUD ==========
    def add_product(self, data: dict) -> int:
        cursor = self.conn.execute(
            """INSERT INTO products (name, description, price, cost_price, category, product_type, tags, storage_link, image_paths)
               VALUES (:name, :description, :price, :cost_price, :category, :product_type, :tags, :storage_link, :image_paths)""",
            data,
        )
        self.conn.commit()
        return cursor.lastrowid

    def update_product(self, product_id: int, data: dict):
        data["id"] = product_id
        self.conn.execute(
            """UPDATE products SET name=:name, description=:description, price=:price,
               cost_price=:cost_price, category=:category, product_type=:product_type,
               tags=:tags, storage_link=:storage_link, image_paths=:image_paths,
               status=:status, updated_at=CURRENT_TIMESTAMP WHERE id=:id""",
            data,
        )
        self.conn.commit()

    def get_product(self, product_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        return dict(row) if row else None

    def get_all_products(self, category=None, status=None) -> list:
        query = "SELECT * FROM products WHERE 1=1"
        params = []
        if category:
            query += " AND category=?"
            params.append(category)
        if status:
            query += " AND status=?"
            params.append(status)
        query += " ORDER BY updated_at DESC"
        return [dict(r) for r in self.conn.execute(query, params).fetchall()]

    def delete_product(self, product_id: int):
        self.conn.execute("DELETE FROM products WHERE id=?", (product_id,))
        self.conn.commit()

    def increment_sales(self, product_id: int):
        self.conn.execute(
            "UPDATE products SET sales_count=sales_count+1, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (product_id,),
        )
        self.conn.commit()

    # ========== 订单 CRUD ==========
    def add_order(self, data: dict) -> int:
        net = data.get("sale_price", 0) - data.get("cost_price", 0) \
              - data.get("shipping_fee", 0) - data.get("platform_fee", 0)
        data["net_profit"] = round(net, 2)
        cursor = self.conn.execute(
            """INSERT INTO orders (product_id, product_name, buyer_name, buyer_contact,
               sale_price, cost_price, shipping_fee, platform_fee, net_profit,
               status, tracking_info, notes, is_virtual)
               VALUES (:product_id, :product_name, :buyer_name, :buyer_contact,
               :sale_price, :cost_price, :shipping_fee, :platform_fee, :net_profit,
               :status, :tracking_info, :notes, :is_virtual)""",
            data,
        )
        self.conn.commit()
        return cursor.lastrowid

    def update_order(self, order_id: int, data: dict):
        data["id"] = order_id
        net = data.get("sale_price", 0) - data.get("cost_price", 0) \
              - data.get("shipping_fee", 0) - data.get("platform_fee", 0)
        data["net_profit"] = round(net, 2)
        self.conn.execute(
            """UPDATE orders SET product_id=:product_id, product_name=:product_name,
               buyer_name=:buyer_name, buyer_contact=:buyer_contact,
               sale_price=:sale_price, cost_price=:cost_price,
               shipping_fee=:shipping_fee, platform_fee=:platform_fee,
               net_profit=:net_profit, status=:status, tracking_info=:tracking_info,
               notes=:notes, email_sent=:email_sent, updated_at=CURRENT_TIMESTAMP
               WHERE id=:id""",
            data,
        )
        self.conn.commit()

    def get_order(self, order_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        return dict(row) if row else None

    def get_all_orders(self, status=None, limit=100) -> list:
        query = "SELECT * FROM orders WHERE 1=1"
        params = []
        if status:
            query += " AND status=?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        return [dict(r) for r in self.conn.execute(query, params).fetchall()]

    def delete_order(self, order_id: int):
        self.conn.execute("DELETE FROM orders WHERE id=?", (order_id,))
        self.conn.commit()

    # ========== 消息模板 CRUD ==========
    def add_template(self, data: dict):
        self.conn.execute(
            "INSERT INTO message_templates (name, category, trigger_keywords, reply_content) VALUES (?, ?, ?, ?)",
            (data["name"], data.get("category", "通用"), data.get("trigger_keywords", ""), data["reply_content"]),
        )
        self.conn.commit()

    def update_template(self, template_id: int, data: dict):
        self.conn.execute(
            "UPDATE message_templates SET name=?, category=?, trigger_keywords=?, reply_content=? WHERE id=?",
            (data["name"], data.get("category", "通用"), data.get("trigger_keywords", ""), data["reply_content"], template_id),
        )
        self.conn.commit()

    def get_all_templates(self, category=None) -> list:
        query = "SELECT * FROM message_templates"
        params = []
        if category:
            query += " WHERE category=?"
            params.append(category)
        query += " ORDER BY category, usage_count DESC"
        return [dict(r) for r in self.conn.execute(query, params).fetchall()]

    def delete_template(self, template_id: int):
        self.conn.execute("DELETE FROM message_templates WHERE id=?", (template_id,))
        self.conn.commit()

    def increment_template_usage(self, template_id: int):
        self.conn.execute(
            "UPDATE message_templates SET usage_count=usage_count+1 WHERE id=?", (template_id,)
        )
        self.conn.commit()

    # ========== 邮件设置 ==========
    def get_email_settings(self) -> dict:
        row = self.conn.execute("SELECT * FROM email_settings WHERE id=1").fetchone()
        return dict(row) if row else {}

    def update_email_settings(self, data: dict):
        self.conn.execute(
            """UPDATE email_settings SET smtp_server=?, smtp_port=?, email_address=?,
               email_password=?, sender_name=?, is_active=? WHERE id=1""",
            (data["smtp_server"], data["smtp_port"], data["email_address"],
             data["email_password"], data.get("sender_name", "闲鱼小店"), data.get("is_active", 0)),
        )
        self.conn.commit()

    # ========== 统计 ==========
    def get_stats(self, start_date=None, end_date=None) -> dict:
        params = []
        date_filter = ""
        if start_date and end_date:
            date_filter = " AND created_at BETWEEN ? AND ?"
            params = [start_date, end_date]

        total_orders = self.conn.execute(
            f"SELECT COUNT(*) as c FROM orders WHERE status!='refunded'{date_filter}", params
        ).fetchone()["c"]
        total_revenue = self.conn.execute(
            f"SELECT COALESCE(SUM(sale_price),0) as s FROM orders WHERE status!='refunded'{date_filter}", params
        ).fetchone()["s"]
        total_profit = self.conn.execute(
            f"SELECT COALESCE(SUM(net_profit),0) as s FROM orders WHERE status!='refunded'{date_filter}", params
        ).fetchone()["s"]
        total_products = self.conn.execute("SELECT COUNT(*) as c FROM products").fetchone()["c"]
        active_products = self.conn.execute("SELECT COUNT(*) as c FROM products WHERE status='active'").fetchone()["c"]

        return {
            "total_orders": total_orders,
            "total_revenue": round(total_revenue, 2),
            "total_profit": round(total_profit, 2),
            "total_products": total_products,
            "active_products": active_products,
        }

    def get_recent_orders(self, limit=10) -> list:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM orders ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()]

    def get_top_products(self, limit=10) -> list:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM products ORDER BY sales_count DESC LIMIT ?", (limit,)
        ).fetchall()]

    # ========== 价格历史 ==========
    def save_price(self, data: dict):
        self.conn.execute(
            "INSERT INTO price_history (product_name, platform, price, shipping, listing_title, listing_url) VALUES (?, ?, ?, ?, ?, ?)",
            (data["product_name"], data["platform"], data["price"], data.get("shipping", 0), data.get("listing_title", ""), data.get("listing_url", "")),
        )
        self.conn.commit()

    def save_prices_batch(self, opportunities: list):
        """批量保存抓取结果"""
        for opp in opportunities:
            product_name = opp["product_name"]
            for plat in opp.get("platform_details", []):
                for item in plat.get("results", []):
                    self.save_price({
                        "product_name": product_name,
                        "platform": plat["platform"],
                        "price": item["price"],
                        "shipping": item.get("shipping", 0),
                        "listing_title": item.get("title", ""),
                        "listing_url": item.get("url", ""),
                    })
        self.conn.execute("UPDATE scrape_meta SET last_fetch_at=CURRENT_TIMESTAMP, total_fetched=total_fetched+1, last_status='success' WHERE id=1")
        self.conn.commit()

    def get_price_history(self, product_name: str = None, platform: str = None, limit: int = 50) -> list:
        query = "SELECT * FROM price_history WHERE 1=1"
        params = []
        if product_name:
            query += " AND product_name=?"
            params.append(product_name)
        if platform:
            query += " AND platform=?"
            params.append(platform)
        query += " ORDER BY fetched_at DESC LIMIT ?"
        params.append(limit)
        return [dict(r) for r in self.conn.execute(query, params).fetchall()]

    def get_latest_prices(self) -> list:
        """获取每个商品在每个平台的最新价格"""
        return [dict(r) for r in self.conn.execute(
            """SELECT product_name, platform, price, shipping, MAX(fetched_at) as fetched_at
               FROM price_history GROUP BY product_name, platform
               ORDER BY product_name, platform"""
        ).fetchall()]

    def get_scrape_meta(self) -> dict:
        row = self.conn.execute("SELECT * FROM scrape_meta WHERE id=1").fetchone()
        return dict(row) if row else {}

    def clear_old_prices(self, days: int = 30):
        """清理30天前的价格数据"""
        self.conn.execute("DELETE FROM price_history WHERE fetched_at < datetime('now', ?)", (f'-{days} days',))
        self.conn.commit()

    def close(self):
        self.conn.close()
