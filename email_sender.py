"""
闲鱼运营助手 - 邮件发送模块
用于虚拟商品自动发货（发送网盘链接）
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import Header


def send_delivery_email(settings: dict, buyer_email: str, buyer_name: str,
                        product_name: str, storage_link: str,
                        order_id: int) -> tuple[bool, str]:
    """
    发送虚拟商品发货邮件
    返回 (是否成功, 消息)
    """
    if not settings.get("is_active"):
        return False, "邮件服务未启用"
    if not settings.get("email_address") or not settings.get("email_password"):
        return False, "邮件账号未配置"
    if not buyer_email:
        return False, "买家邮箱为空"

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = Header(f"【{settings.get('sender_name', '小店')}】您的商品「{product_name}」已发货", "utf-8")
        msg["From"] = f"{settings.get('sender_name', '小店')} <{settings['email_address']}>"
        msg["To"] = buyer_email

        html_body = f"""
        <div style="max-width:600px;margin:0 auto;font-family:'Microsoft YaHei',sans-serif;color:#333;">
            <div style="background:#ff5000;color:#fff;padding:20px;text-align:center;border-radius:8px 8px 0 0;">
                <h1 style="margin:0;font-size:22px;">📦 发货通知</h1>
            </div>
            <div style="background:#fff;padding:30px;border:1px solid #eee;border-top:none;border-radius:0 0 8px 8px;">
                <p style="font-size:16px;">亲爱的 <b>{buyer_name}</b>，您好！</p>
                <p style="font-size:15px;line-height:1.8;">
                    您购买的 <b style="color:#ff5000;">{product_name}</b> 已发货~<br>
                    订单编号：<b>{order_id}</b>
                </p>
                <div style="background:#fff7e6;border-left:4px solid #ff5000;padding:16px;margin:20px 0;border-radius:4px;">
                    <p style="margin:0;font-size:15px;"><b>📎 下载链接：</b></p>
                    <p style="margin:8px 0 0;font-size:14px;word-break:break-all;color:#ff5000;">{storage_link}</p>
                </div>
                <p style="font-size:13px;color:#999;line-height:1.8;">
                    ⚠️ 如链接失效请及时联系我补发<br>
                    ✅ 确认收货后请给个好评，感谢支持！<br>
                    🙏 使用中有任何问题随时沟通
                </p>
                <hr style="border:none;border-top:1px solid #eee;margin:20px 0;">
                <p style="font-size:12px;color:#bbb;text-align:center;">
                    此邮件由系统自动发送·闲鱼运营助手
                </p>
            </div>
        </div>
        """

        msg.attach(MIMEText(html_body, "html", "utf-8"))

        smtp_server = settings["smtp_server"]
        smtp_port = int(settings["smtp_port"])

        if smtp_port == 465:
            server = smtplib.SMTP_SSL(smtp_server, smtp_port, timeout=10)
        else:
            server = smtplib.SMTP(smtp_server, smtp_port, timeout=10)
            server.starttls()

        server.login(settings["email_address"], settings["email_password"])
        server.sendmail(settings["email_address"], buyer_email, msg.as_string())
        server.quit()

        return True, f"邮件已发送至 {buyer_email}"

    except smtplib.SMTPAuthenticationError:
        return False, "邮箱登录失败，请检查邮箱地址和授权码"
    except smtplib.SMTPConnectError:
        return False, "无法连接邮件服务器，请检查SMTP地址和端口"
    except Exception as e:
        return False, f"发送失败: {str(e)}"


def test_email_connection(settings: dict) -> tuple[bool, str]:
    """测试邮件服务器连接"""
    try:
        if not settings.get("email_address") or not settings.get("email_password"):
            return False, "邮箱地址或授权码未填写"

        smtp_server = settings["smtp_server"]
        smtp_port = int(settings["smtp_port"])

        if smtp_port == 465:
            server = smtplib.SMTP_SSL(smtp_server, smtp_port, timeout=10)
        else:
            server = smtplib.SMTP(smtp_server, smtp_port, timeout=10)
            server.starttls()

        server.login(settings["email_address"], settings["email_password"])
        server.quit()
        return True, "邮件服务器连接成功！"

    except smtplib.SMTPAuthenticationError:
        return False, "认证失败：请确认使用授权码而非登录密码（QQ邮箱需在设置中生成授权码）"
    except smtplib.SMTPConnectError:
        return False, f"无法连接 {smtp_server}:{smtp_port}，请检查地址和端口"
    except Exception as e:
        return False, f"连接测试失败: {str(e)}"
