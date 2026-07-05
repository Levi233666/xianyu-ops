/**
 * 闲鱼运营助手 - 前端交互逻辑
 */

// ==================== 工具函数 ====================

function toast(msg, type) {
  type = type || '';
  var el = document.createElement('div');
  el.className = 'toast ' + type;
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(function() { el.remove(); }, 2500);
}

function $(id) { return document.getElementById(id); }

function formatMoney(n) {
  return '¥' + parseFloat(n || 0).toFixed(2);
}

function statusTag(status, map) {
  if (!map[status]) return '';
  return '<span class="tag tag-' + status + '">' + map[status] + '</span>';
}

var STATUS_MAP = { active:'在售', inactive:'已下架', sold:'已售出' };
var ORDER_STATUS_MAP = { pending:'待处理', paid:'已付款', shipped:'已发货', completed:'已完成', refunded:'已退款' };

async function api(url, opts) {
  try {
    var resp = await fetch(url, opts);
    var data = await resp.json();
    return data;
  } catch (e) {
    toast('网络错误: ' + e.message, 'error');
    throw e;
  }
}

function openModal(id) { $(id).style.display = 'flex'; }
function closeModal(id) { $(id).style.display = 'none'; }

function copyText(elId) {
  var el = $(elId);
  var range = document.createRange();
  range.selectNodeContents(el);
  var sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
  document.execCommand('copy');
  sel.removeAllRanges();
  toast('已复制到剪贴板');
}

// ==================== 标签切换 ====================

document.querySelectorAll('.nav-item').forEach(function(item) {
  item.addEventListener('click', function(e) {
    e.preventDefault();
    document.querySelectorAll('.nav-item').forEach(function(n) { n.classList.remove('active'); });
    item.classList.add('active');
    var tab = item.dataset.tab;
    document.querySelectorAll('.tab-content').forEach(function(s) { s.classList.remove('active'); });
    $('tab-' + tab).classList.add('active');
    if (tab === 'dashboard') loadDashboard();
    if (tab === 'products') loadProducts();
    if (tab === 'orders') loadOrders();
    if (tab === 'messages') loadTemplates();
    if (tab === 'settings') loadEmailSettings();
    if (tab === 'profit') {}  // profit tab is static, no load needed
  });
});

// ==================== 数据看板 ====================

async function loadDashboard() {
  var stats = await api('/api/stats');
  var html = '';
  var items = [
    { label: '商品总数', value: stats.total_products, cls: '' },
    { label: '在售商品', value: stats.active_products, cls: '' },
    { label: '总订单', value: stats.total_orders, cls: '' },
    { label: '总营收', value: formatMoney(stats.total_revenue), cls: 'revenue' },
    { label: '总利润', value: formatMoney(stats.total_profit), cls: 'profit' },
  ];
  items.forEach(function(item) {
    html += '<div class="stat-card"><div class="stat-label">' + item.label + '</div><div class="stat-value ' + item.cls + '">' + item.value + '</div></div>';
  });
  $('stats-cards').innerHTML = html;

  // 最近订单
  var orderRows = '';
  (stats.recent_orders || []).forEach(function(o) {
    orderRows += '<tr><td>' + o.product_name + '</td><td>' + o.buyer_name + '</td><td>' + formatMoney(o.sale_price) + '</td><td style="color:#52c41a">' + formatMoney(o.net_profit) + '</td><td>' + statusTag(o.status, ORDER_STATUS_MAP) + '</td></tr>';
  });
  if (!orderRows) orderRows = '<tr><td colspan="5" style="color:#999;text-align:center">暂无订单</td></tr>';
  $('tbl-recent-orders').querySelector('tbody').innerHTML = orderRows;

  // 热销商品
  var prodRows = '';
  (stats.top_products || []).forEach(function(p) {
    prodRows += '<tr><td>' + p.name + '</td><td>' + formatMoney(p.price) + '</td><td>' + p.sales_count + '</td><td>' + statusTag(p.status, STATUS_MAP) + '</td></tr>';
  });
  if (!prodRows) prodRows = '<tr><td colspan="4" style="color:#999;text-align:center">暂无商品</td></tr>';
  $('tbl-top-products').querySelector('tbody').innerHTML = prodRows;
}

// ==================== 商品管理 ====================

async function loadProducts() {
  var cat = $('filter-category').value;
  var st = $('filter-status').value;
  var params = new URLSearchParams();
  if (cat) params.append('category', cat);
  if (st) params.append('status', st);
  var products = await api('/api/products?' + params.toString());
  var rows = '';
  products.forEach(function(p) {
    rows += '<tr>' +
      '<td>' + p.id + '</td>' +
      '<td><b>' + p.name + '</b></td>' +
      '<td>' + (p.category === 'virtual' ? '<span class="tag tag-virtual">虚拟</span>' : '<span class="tag tag-physical">实体</span>') + '</td>' +
      '<td>' + formatMoney(p.price) + '</td>' +
      '<td>' + formatMoney(p.cost_price) + '</td>' +
      '<td>' + p.sales_count + '</td>' +
      '<td>' + statusTag(p.status, STATUS_MAP) + '</td>' +
      '<td><div class="btn-group">' +
        '<button class="btn btn-sm" onclick="editProduct(' + p.id + ')">编辑</button>' +
        '<button class="btn btn-sm btn-danger" onclick="deleteProduct(' + p.id + ')">删除</button>' +
      '</div></td>' +
      '</tr>';
  });
  if (!rows) rows = '<tr><td colspan="8" style="color:#999;text-align:center;padding:30px">还没有商品，点击右上角「添加商品」开始</td></tr>';
  $('tbl-products').querySelector('tbody').innerHTML = rows;
}

$('filter-category').addEventListener('change', loadProducts);
$('filter-status').addEventListener('change', loadProducts);

function openProductForm() {
  $('product-modal-title').textContent = '添加商品';
  $('product-form').reset();
  $('prod-id').value = '';
  $('prod-status').value = 'active';
  openModal('product-modal');
}

async function editProduct(id) {
  var p = await api('/api/products/' + id);
  $('product-modal-title').textContent = '编辑商品';
  $('prod-id').value = p.id;
  $('prod-name').value = p.name;
  $('prod-price').value = p.price;
  $('prod-cost').value = p.cost_price;
  $('prod-category').value = p.category;
  $('prod-status').value = p.status;
  $('prod-type').value = p.product_type || '';
  $('prod-desc').value = p.description;
  $('prod-link').value = p.storage_link || '';
  try { $('prod-tags').value = JSON.parse(p.tags).join(','); } catch(e) { $('prod-tags').value = ''; }
  openModal('product-modal');
}

async function deleteProduct(id) {
  if (!confirm('确定要删除这个商品吗？此操作不可撤销。')) return;
  await api('/api/products/' + id, { method: 'DELETE' });
  toast('商品已删除', 'success');
  loadProducts();
}

$('product-form').addEventListener('submit', async function(e) {
  e.preventDefault();
  var id = $('prod-id').value;
  var tagsStr = $('prod-tags').value.trim();
  var tags = tagsStr ? tagsStr.split(',').map(function(s){ return s.trim(); }).filter(Boolean) : [];
  var data = {
    name: $('prod-name').value.trim(),
    description: $('prod-desc').value.trim(),
    price: parseFloat($('prod-price').value) || 0,
    cost_price: parseFloat($('prod-cost').value) || 0,
    category: $('prod-category').value,
    product_type: $('prod-type').value.trim(),
    status: $('prod-status').value,
    tags: tags,
    storage_link: $('prod-link').value.trim(),
    image_paths: [],
  };
  var method = id ? 'PUT' : 'POST';
  var url = id ? '/api/products/' + id : '/api/products';
  var resp = await api(url, { method: method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  if (resp.error) { toast(resp.error, 'error'); return; }
  toast(resp.msg, 'success');
  closeModal('product-modal');
  loadProducts();
});

// ==================== 订单管理 ====================

async function loadOrders() {
  var st = $('order-filter-status').value;
  var params = new URLSearchParams();
  if (st) params.append('status', st);
  var orders = await api('/api/orders?' + params.toString());
  var rows = '';
  orders.forEach(function(o) {
    var actions = '<div class="btn-group">' +
      '<button class="btn btn-sm" onclick="editOrder(' + o.id + ')">编辑</button>' +
      '<button class="btn btn-sm btn-danger" onclick="deleteOrder(' + o.id + ')">删除</button>';
    if (o.is_virtual && !o.email_sent) {
      actions += '<button class="btn btn-sm btn-primary" onclick="sendOrderEmail(' + o.id + ')">📧发货</button>';
    }
    actions += '</div>';
    rows += '<tr>' +
      '<td>' + o.id + '</td>' +
      '<td><b>' + o.product_name + '</b></td>' +
      '<td>' + o.buyer_name + '</td>' +
      '<td>' + formatMoney(o.sale_price) + '</td>' +
      '<td>' + formatMoney(o.cost_price) + '</td>' +
      '<td>' + formatMoney(o.shipping_fee + o.platform_fee) + '</td>' +
      '<td style="color:#52c41a;font-weight:600">' + formatMoney(o.net_profit) + '</td>' +
      '<td>' + statusTag(o.status, ORDER_STATUS_MAP) + (o.email_sent ? ' <span class="tag tag-shipped">📧已发</span>' : '') + '</td>' +
      '<td>' + actions + '</td>' +
      '</tr>';
  });
  if (!rows) rows = '<tr><td colspan="9" style="color:#999;text-align:center;padding:30px">还没有订单，点击右上角「录入订单」开始</td></tr>';
  $('tbl-orders').querySelector('tbody').innerHTML = rows;
}

$('order-filter-status').addEventListener('change', loadOrders);

function openOrderForm() {
  $('order-modal-title').textContent = '录入订单';
  $('order-form').reset();
  $('order-id').value = '';
  $('order-status').value = 'pending';
  openModal('order-modal');
}

async function editOrder(id) {
  var o = await api('/api/orders/' + id);
  $('order-modal-title').textContent = '编辑订单';
  $('order-id').value = o.id;
  $('order-product-id').value = o.product_id || '';
  $('order-product-name').value = o.product_name;
  $('order-buyer').value = o.buyer_name || '';
  $('order-contact').value = o.buyer_contact || '';
  $('order-price').value = o.sale_price;
  $('order-cost').value = o.cost_price;
  $('order-shipping').value = o.shipping_fee;
  $('order-fee').value = o.platform_fee;
  $('order-is-virtual').value = o.is_virtual;
  $('order-status').value = o.status;
  $('order-tracking').value = o.tracking_info || '';
  $('order-notes').value = o.notes || '';
  openModal('order-modal');
}

async function deleteOrder(id) {
  if (!confirm('确定删除此订单吗？')) return;
  await api('/api/orders/' + id, { method: 'DELETE' });
  toast('订单已删除', 'success');
  loadOrders();
}

async function sendOrderEmail(id) {
  if (!confirm('确认发送发货邮件给买家？')) return;
  var resp = await api('/api/orders/' + id + '/send-email', { method: 'POST' });
  if (resp.success) {
    toast(resp.msg, 'success');
  } else {
    toast(resp.msg, 'error');
  }
  loadOrders();
}

$('order-form').addEventListener('submit', async function(e) {
  e.preventDefault();
  var id = $('order-id').value;
  var data = {
    product_id: parseInt($('order-product-id').value) || 0,
    product_name: $('order-product-name').value.trim(),
    buyer_name: $('order-buyer').value.trim(),
    buyer_contact: $('order-contact').value.trim(),
    sale_price: parseFloat($('order-price').value) || 0,
    cost_price: parseFloat($('order-cost').value) || 0,
    shipping_fee: parseFloat($('order-shipping').value) || 0,
    platform_fee: parseFloat($('order-fee').value) || 0,
    is_virtual: parseInt($('order-is-virtual').value),
    status: $('order-status').value,
    tracking_info: $('order-tracking').value.trim(),
    notes: $('order-notes').value.trim(),
  };
  var method = id ? 'PUT' : 'POST';
  var url = id ? '/api/orders/' + id : '/api/orders';
  var resp = await api(url, { method: method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  if (resp.error) { toast(resp.error, 'error'); return; }
  toast(resp.msg, 'success');
  closeModal('order-modal');
  loadOrders();
});

// ==================== 文案生成 ====================

async function generateCopy() {
  var name = $('copy-name').value.trim();
  if (!name) { toast('请输入商品名称', 'error'); return; }
  var resp = await api('/api/copywriter/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      name: name,
      style: $('copy-style').value,
      category_name: $('copy-category').value,
      price: $('copy-price').value,
      specs: $('copy-specs').value,
      reason: $('copy-reason').value,
      experience: $('copy-experience').value,
      target_user: $('copy-target').value,
      package_content: $('copy-package').value,
      free_shipping: $('copy-freeshipping').checked,
    }),
  });
  $('result-title').textContent = resp.title;
  $('result-desc').textContent = resp.description;
  $('result-tags').textContent = resp.tags;
  $('copy-result').style.display = 'block';
}

// ==================== 消息模板 ====================

async function loadTemplates() {
  var tmps = await api('/api/templates');
  var html = '';
  tmps.forEach(function(t) {
    html += '<div class="template-card">' +
      '<div class="tpl-header"><span class="tpl-name">' + t.name + '</span><span class="tpl-category">' + t.category + '</span></div>' +
      '<div class="tpl-keywords">关键词: ' + (t.trigger_keywords || '通用') + '</div>' +
      '<div class="tpl-content">' + t.reply_content + '</div>' +
      '<div class="tpl-actions">' +
        '<button class="btn btn-sm" onclick="copyTemplateContent(' + t.id + ')">📋 复制</button>' +
        '<button class="btn btn-sm" onclick="editTemplate(' + t.id + ')">✏️ 编辑</button>' +
        '<button class="btn btn-sm btn-danger" onclick="deleteTemplate(' + t.id + ')">删除</button>' +
        '<span class="tpl-usage">已用' + t.usage_count + '次</span>' +
      '</div></div>';
  });
  if (!html) html = '<p style="color:#999">还没有消息模板</p>';
  $('template-list').innerHTML = html;
}

function openTemplateForm() {
  $('template-modal-title').textContent = '添加消息模板';
  $('template-form').reset();
  $('tpl-id').value = '';
  openModal('template-modal');
}

async function editTemplate(id) {
  var tmps = await api('/api/templates');
  var t = tmps.find(function(x) { return x.id === id; });
  if (!t) return;
  $('template-modal-title').textContent = '编辑消息模板';
  $('tpl-id').value = t.id;
  $('tpl-name').value = t.name;
  $('tpl-category').value = t.category;
  $('tpl-keywords').value = t.trigger_keywords;
  $('tpl-content').value = t.reply_content;
  openModal('template-modal');
}

async function deleteTemplate(id) {
  if (!confirm('确定删除此模板吗？')) return;
  await api('/api/templates/' + id, { method: 'DELETE' });
  toast('模板已删除', 'success');
  loadTemplates();
}

async function copyTemplateContent(id) {
  var tmps = await api('/api/templates');
  var t = tmps.find(function(x) { return x.id === id; });
  if (!t) return;
  navigator.clipboard.writeText(t.reply_content).then(function() {
    toast('已复制到剪贴板，去闲鱼粘贴吧~');
    api('/api/templates/' + id + '/use', { method: 'POST' });
    loadTemplates();
  }).catch(function() {
    toast('复制失败，请手动复制', 'error');
  });
}

$('template-form').addEventListener('submit', async function(e) {
  e.preventDefault();
  var id = $('tpl-id').value;
  var data = {
    name: $('tpl-name').value.trim(),
    category: $('tpl-category').value.trim() || '通用',
    trigger_keywords: $('tpl-keywords').value.trim(),
    reply_content: $('tpl-content').value.trim(),
  };
  var method = id ? 'PUT' : 'POST';
  var url = id ? '/api/templates/' + id : '/api/templates';
  var resp = await api(url, { method: method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  if (resp.error) { toast(resp.error, 'error'); return; }
  toast(resp.msg, 'success');
  closeModal('template-modal');
  loadTemplates();
});

// ==================== 邮件设置 ====================

async function loadEmailSettings() {
  var s = await api('/api/email-settings');
  $('email-smtp').value = s.smtp_server || 'smtp.qq.com';
  $('email-port').value = s.smtp_port || 465;
  $('email-addr').value = s.email_address || '';
  $('email-pwd').value = s.email_password || '';
  $('email-sender').value = s.sender_name || '闲鱼小店';
  $('email-active').checked = !!s.is_active;
}

async function saveEmailSettings() {
  var data = {
    smtp_server: $('email-smtp').value.trim(),
    smtp_port: parseInt($('email-port').value) || 465,
    email_address: $('email-addr').value.trim(),
    email_password: $('email-pwd').value.trim(),
    sender_name: $('email-sender').value.trim() || '闲鱼小店',
    is_active: $('email-active').checked ? 1 : 0,
  };
  await api('/api/email-settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  toast('邮件设置已保存', 'success');
}

async function testEmail() {
  var data = {
    smtp_server: $('email-smtp').value.trim(),
    smtp_port: parseInt($('email-port').value) || 465,
    email_address: $('email-addr').value.trim(),
    email_password: $('email-pwd').value.trim(),
  };
  var resp = await api('/api/email-settings/test', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  var el = $('email-test-msg');
  if (resp.success) {
    el.innerHTML = '<span style="color:#52c41a">✅ ' + resp.msg + '</span>';
  } else {
    el.innerHTML = '<span style="color:#ff4d4f">❌ ' + resp.msg + '</span>';
  }
}

// ==================== 利润计算 ====================

var calcTimer = null;

function autoCalcProfit() {
  clearTimeout(calcTimer);
  calcTimer = setTimeout(doCalcProfit, 300);
}

async function doCalcProfit() {
  var purchase = parseFloat($('calc-purchase').value);
  if (!purchase || purchase <= 0) {
    $('calc-result').style.display = 'none';
    return;
  }
  var selling = parseFloat($('calc-selling').value) || 0;
  var shipping = parseFloat($('calc-shipping').value) || 0;
  var rate = parseInt($('calc-rate').value) || 30;

  var url = selling > 0 ? '/api/profit/calculate' : '/api/profit/suggest';
  var body = { purchase_price: purchase, shipping: shipping, target_rate: rate };
  if (selling > 0) body.selling_price = selling;

  var resp = await api(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (resp.error) { toast(resp.error, 'error'); return; }

  $('calc-result').style.display = 'block';

  if (selling > 0) {
    $('res-price').textContent = formatMoney(resp.selling_price);
    $('res-profit').textContent = formatMoney(resp.net_profit);
    $('res-rate').textContent = resp.profit_rate + '%';
    $('res-cost').textContent = formatMoney(resp.purchase_price);
    $('res-ship').textContent = formatMoney(resp.shipping);
    $('res-fee').textContent = formatMoney(resp.platform_fee);
    $('res-breakeven').textContent = formatMoney(0);
  } else {
    $('res-price').textContent = formatMoney(resp.recommend.price);
    $('res-profit').textContent = formatMoney(resp.recommend.profit);
    $('res-rate').textContent = resp.recommend.rate + '%';
    $('res-cost').textContent = formatMoney(resp.base_cost);
    $('res-ship').textContent = formatMoney(shipping);
    $('res-fee').textContent = formatMoney(resp.recommend.price * 0.006);
    $('res-breakeven').textContent = formatMoney(resp.breakeven_price);
  }
}

var compareTimer = null;

function autoCompare() {
  clearTimeout(compareTimer);
  compareTimer = setTimeout(doCompare, 400);
}

async function doCompare() {
  var pdd = parseFloat($('cmp-pdd').value) || 0;
  var alibaba = parseFloat($('cmp-1688').value) || 0;
  var tb = parseFloat($('cmp-tb').value) || 0;
  if (!pdd && !alibaba && !tb) {
    $('compare-result').style.display = 'none';
    return;
  }

  var selling = parseFloat($('compare-selling').value) || null;
  var rate = parseInt($('compare-rate').value) || 30;

  var resp = await api('/api/profit/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      product_name: $('compare-name').value.trim(),
      purchase_prices: { pdd: pdd, '1688': alibaba, taobao: tb },
      selling_price: selling,
      target_rate: rate,
    }),
  });

  $('compare-result').style.display = 'block';
  var rows = '';
  resp.platforms.forEach(function(p) {
    if (p.skipped) {
      rows += '<tr><td>' + p.platform_icon + ' ' + p.platform_name + '</td><td colspan="5" style="color:#999">未填写进价</td></tr>';
    } else {
      var bestMark = p.platform === resp.best_platform ? ' 🏆' : '';
      rows += '<tr style="' + (p.platform === resp.best_platform ? 'background:#f6ffed' : '') + '">' +
        '<td><b>' + p.platform_icon + ' ' + p.platform_name + bestMark + '</b></td>' +
        '<td>' + formatMoney(p.purchase_price) + '</td>' +
        '<td style="color:#ff5000;font-weight:600">' + formatMoney(p.profit.selling_price) + '</td>' +
        '<td style="color:#52c41a;font-weight:600">' + formatMoney(p.profit.net_profit) + '</td>' +
        '<td>' + p.profit.profit_rate + '%</td>' +
        '<td style="font-size:12px;color:#666">' + (p.profit.is_profitable ? '✅ 有利可图' : '❌ 亏本') + '</td>' +
        '</tr>';
    }
  });
  $('tbl-compare').querySelector('tbody').innerHTML = rows;

  if (resp.best_platform) {
    var bestInfo = resp.platforms.find(function(p) { return p.platform === resp.best_platform; });
    $('compare-best').innerHTML = '🏆 <b>推荐从「' + bestInfo.platform_name + '」进货</b>，预计每单净利润 <b style="color:#52c41a">' + formatMoney(resp.best_profit) + '</b> 元 —— ' + bestInfo.tip;
    $('compare-best').style.display = 'block';
  } else {
    $('compare-best').style.display = 'none';
  }
}

// ==================== 自动抓取 ====================

async function runAutoScrape() {
  var btn = $('btn-scrape');
  btn.disabled = true;
  btn.textContent = '抓取中...';
  $('scrape-progress').style.display = 'block';
  $('scrape-status').textContent = '正在抓取...';

  try {
    var resp = await api('/api/scrape/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ platforms: ['1688', 'pdd'], max_items: 20 }),
    });

    $('scrape-progress').style.display = 'none';
    $('scrape-status').textContent = '上次抓取: ' + new Date().toLocaleTimeString();

    if (resp.error) {
      toast(resp.error, 'error');
      $('scrape-results').style.display = 'none';
      return;
    }

    displayScrapeResults(resp);
  } catch (e) {
    $('scrape-status').textContent = '抓取失败';
    toast('抓取失败: ' + e.message, 'error');
    $('scrape-progress').style.display = 'none';
  } finally {
    btn.disabled = false;
    btn.textContent = '🔄 开始抓取';
  }
}

function displayScrapeResults(data) {
  $('scrape-results').style.display = 'block';
  var opps = data.opportunities || [];
  var rows = '';

  opps.forEach(function(o) {
    var platformName = o.best_platform === '1688' ? '1688' : (o.best_platform === 'pdd' ? '拼多多' : o.best_platform);
    var profitColor = o.expected_profit > 10 ? '#52c41a' : (o.expected_profit > 0 ? '#faad14' : '#ff4d4f');
    var recommendTag = o.expected_profit > 15 ? ' 🔥' : (o.expected_profit > 8 ? ' 👍' : '');

    rows += '<tr>' +
      '<td><b>' + o.product_name + recommendTag + '</b></td>' +
      '<td>' + (o.category || '') + '</td>' +
      '<td style="font-weight:600">' + formatMoney(o.best_purchase_price) + '</td>' +
      '<td>' + platformName + '</td>' +
      '<td style="color:#ff5000;font-weight:600">' + formatMoney(o.recommend_selling_price) + '</td>' +
      '<td style="color:' + profitColor + ';font-weight:600">' + formatMoney(o.expected_profit) + '</td>' +
      '<td>' + o.profit_rate + '%</td>' +
      '<td><button class="btn btn-sm" onclick="copyTextContent(\'' + o.product_name + ' ' + formatMoney(o.recommend_selling_price) + '\')">复制</button></td>' +
      '</tr>';
  });

  if (!rows) rows = '<tr><td colspan="8" style="color:#999;text-align:center">暂无结果，请检查网络后重试</td></tr>';
  $('tbl-scrape').querySelector('tbody').innerHTML = rows;

  $('scrape-summary').innerHTML =
    '共检查 <b>' + data.total_checked + '</b> 个商品，' +
    '<b style="color:#52c41a">' + data.profitable_count + '</b> 个可盈利。' +
    (data.top_pick ? ' 最佳机会：<b>' + data.top_pick.product_name + '</b>（预估利润' + formatMoney(data.top_pick.expected_profit) + '）' : '');
}

async function quickSearch() {
  var kw = $('quick-search').value.trim();
  if (!kw) { toast('请输入商品名', 'error'); return; }

  $('quick-result').style.display = 'block';
  $('quick-result').innerHTML = '<span style="color:#999">搜索中...</span>';

  var resp = await api('/api/scrape/single', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ keyword: kw, platforms: ['1688', 'pdd'] }),
  });

  var html = '<table class="table"><thead><tr><th>平台</th><th>商品</th><th>价格</th></tr></thead><tbody>';
  resp.platforms.forEach(function(p) {
    if (p.results && p.results.length > 0) {
      p.results.forEach(function(r) {
        html += '<tr><td>' + p.platform_name + '</td><td>' + r.title + '</td><td style="font-weight:600;color:#ff5000">' + formatMoney(r.price) + '</td></tr>';
      });
    } else {
      html += '<tr><td>' + p.platform_name + '</td><td colspan="2" style="color:#999">' + (p.error || '无结果') + '</td></tr>';
    }
  });
  html += '</tbody></table>';
  $('quick-result').innerHTML = html;
}

function copyTextContent(text) {
  navigator.clipboard.writeText(text).then(function() {
    toast('已复制');
  }).catch(function() {
    toast('复制失败', 'error');
  });
}

// 启动时自动检查抓取状态
async function checkScrapeStatus() {
  var resp = await api('/api/scrape/status');
  if (resp.meta && resp.meta.last_fetch_at) {
    $('scrape-status').textContent = '上次抓取: ' + resp.meta.last_fetch_at;
  }
  if (resp.latest_prices && resp.latest_prices.length > 0) {
    $('scrape-results').style.display = 'block';
    // 简化展示最新价格
    var grouped = {};
    resp.latest_prices.forEach(function(p) {
      if (!grouped[p.product_name]) grouped[p.product_name] = {};
      grouped[p.product_name][p.platform] = p.price;
    });
    var rows = '';
    Object.keys(grouped).forEach(function(name) {
      var p1688 = grouped[name]['1688'] || '-';
      var pdd = grouped[name]['pdd'] || '-';
      rows += '<tr><td><b>' + name + '</b></td><td>-</td>' +
        '<td style="font-weight:600">' + (typeof p1688 === 'number' ? formatMoney(p1688) : p1688) + '/' + (typeof pdd === 'number' ? formatMoney(pdd) : pdd) + '</td>' +
        '<td>' + (typeof p1688 === 'number' ? '1688' : (typeof pdd === 'number' ? '拼多多' : '-')) + '</td>' +
        '<td style="color:#999">需刷新</td><td style="color:#999">-</td><td>-</td><td></td></tr>';
    });
    if (rows) {
      $('tbl-scrape').querySelector('tbody').innerHTML = rows;
      $('scrape-summary').innerHTML = '显示上次缓存数据，点击「开始抓取」获取最新价格';
    }
  }
}

// ==================== 初始加载 ====================
loadDashboard();
checkScrapeStatus();
