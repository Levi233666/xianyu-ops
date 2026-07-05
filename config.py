"""
闲鱼运营助手 - 配置文件
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "xianyu_ops.db")

# 邮件配置（虚拟商品自动发货用）
EMAIL_CONFIG = {
    "smtp_server": "smtp.qq.com",
    "smtp_port": 465,
    "email_address": "",
    "email_password": "",  # QQ邮箱授权码，非登录密码
    "sender_name": "闲鱼小店",
}

# 默认网盘链接模板
DEFAULT_STORAGE_LINK = "https://pan.baidu.com/s/xxxxx 提取码: xxxx"

# 商品类型
PRODUCT_TYPES = {
    "virtual": "虚拟商品",
    "physical": "实体商品",
}

# 商品状态
PRODUCT_STATUS = {
    "active": "在售",
    "inactive": "已下架",
    "sold": "已售出",
}

# 订单状态
ORDER_STATUS = {
    "pending": "待处理",
    "paid": "已付款",
    "shipped": "已发货",
    "completed": "已完成",
    "refunded": "已退款",
}

# 文案风格
COPY_STYLES = {
    "zhongcao": "种草风 - 亲切活泼，适合年轻群体",
    "professional": "专业风 - 简洁利落，适合工具/教程类",
    "simple": "简约风 - 直接明了，适合实物转卖",
}
