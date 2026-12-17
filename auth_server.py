from flask import Flask, request, jsonify, Response
import os, time, json, random, string

app = Flask(__name__)
ADMIN_PWD = os.environ.get("ADMIN_PWD", "123456")
DB_FILE = "db.json"

def load():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("keys", {})
                data.setdefault("feedback", {})
                data.setdefault("commands", {})
                return data
        except Exception:
            pass
    return {"keys": {}, "feedback": {}, "commands": {}}

def save(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False)

def key_valid(db, key):
    info = db["keys"].get(key)
    if not info:
        return False, "卡密不存在"
    if time.time() > info.get("expire", 0):
        return False, "卡密已过期"
    if info.get("disabled"):
        return False, "卡密已被禁用"
    return True, "ok"

@app.route("/")
def home():
    return "Gem Auth Server is running."

@app.route("/gen")
def gen():
    if request.args.get("pwd") != ADMIN_PWD:
        return "密码错误", 401
    days = int(request.args.get("days", 30))
    key = "GEM-" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    db = load()
    db["keys"][key] = {"expire": time.time() + days * 86400, "created": time.time(), "disabled": False}
    save(db)
    return f"生成成功：{key} （有效 {days} 天）"

@app.route("/verify", methods=["POST"])
def verify():
    data = request.json or {}
    key = str(data.get("key", "")).strip().upper()
    db = load()
    ok, msg = key_valid(db, key)
    if not ok:
        return jsonify({"ok": False, "msg": msg}), 403
    return jsonify({"ok": True, "msg": "验证通过"})

@app.route("/heartbeat", methods=["POST"])
def heartbeat():
    data = request.json or {}
    key = str(data.get("key", "")).strip().upper()
    db = load()
    ok, msg = key_valid(db, key)
    if not ok:
        return jsonify({"ok": False, "msg": msg, "commands": []}), 403

    db["feedback"][key] = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "ts": time.time(),
        "status": data.get("status", ""),
        "is_running": data.get("is_running", False),
        "is_paused": data.get("is_paused", False),
        "server": data.get("server", ""),
        "x": data.get("x", ""),
        "y": data.get("y", ""),
        "center_x": data.get("center_x", ""),
        "center_y": data.get("center_y", ""),
        "gem_count": data.get("gem_count", 0),
        "coords": data.get("coords", [])[-50:],
        "logs": data.get("logs", [])[-15:]
    }

    cmds = db["commands"].get(key, [])
    db["commands"][key] = []
    save(db)
    return jsonify({"ok": True, "commands": cmds})

@app.route("/remote_data")
def remote_data():
    key = str(request.args.get("key", "")).strip().upper()
    db = load()
    ok, msg = key_valid(db, key)
    if not ok:
        return jsonify({"ok": False, "msg": msg}), 403
    info = db["keys"][key]
    return jsonify({
        "ok": True,
        "expire": info.get("expire", 0),
        "feedback": db["feedback"].get(key)
    })

@app.route("/remote_cmd", methods=["POST"])
def remote_cmd():
    data = request.json or {}
    key = str(data.get("key", "")).strip().upper()
    action = data.get("action", "")
    payload = data.get("payload", {})
    db = load()
    ok, msg = key_valid(db, key)
    if not ok:
        return jsonify({"ok": False, "msg": msg}), 403
    db["commands"].setdefault(key, []).append({
        "id": int(time.time() * 1000),
        "action": action,
        "payload": payload,
        "ts": time.time()
    })
    save(db)
    return jsonify({"ok": True, "msg": "指令已下发"})

@app.route("/remote")
def remote_page():
    html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>宝石雷达 - 手机远程控制</title>
<style>
  body { font-family: -apple-system, sans-serif; background: #0f172a; color: #f8fafc; padding: 14px; margin: 0; }
  .card { background: rgba(30,41,59,0.8); border: 1px solid rgba(255,255,255,0.1); border-radius: 12px; padding: 14px; margin-bottom: 12px; }
  h2 { font-size: 18px; margin: 0 0 12px 0; }
  input, select { background: #020617; color: #fff; border: 1px solid #334155; border-radius: 8px; padding: 10px; font-size: 14px; width: 100%; box-sizing: border-box; margin-bottom: 8px; }
  button { border: none; border-radius: 8px; padding: 10px 12px; font-weight: bold; font-size: 14px; color: #fff; margin: 4px 4px 4px 0; }
  .green { background: #10b981; } .blue { background: #3b82f6; } .yellow { background: #f59e0b; color:#000; } .red { background: #ef4444; } .gray { background: #475569; }
  .row { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; }
  .row input { flex: 1; margin-bottom: 0; }
  .badge { display:inline-block; padding:4px 8px; border-radius: 99px; font-size:12px; background:#1e293b; }
  .running { background: rgba(16,185,129,0.25); color:#34d399; }
  .stopped { background: rgba(239,68,68,0.25); color:#f87171; }
  .log { background:#000; color:#a7f3d0; font-family: monospace; font-size:12px; height:140px; overflow:auto; padding:10px; border-radius:8px; white-space:pre-wrap; }
  table { width:100%; border-collapse: collapse; font-size:12px; }
  th, td { border-bottom: 1px solid rgba(255,255,255,0.08); padding: 6px 4px; text-align:center; }
  th { color:#94a3b8; }
  .small { font-size:12px; color:#94a3b8; }
</style>
</head>
<body>
<div id="loginCard" class="card">
  <h2>🔑 输入卡密</h2>
  <input id="keyInput" placeholder="例如 GEM-XXXXXX" />
  <button class="blue" onclick="doLogin()">进入控制台</button>
  <div id="loginMsg" class="small" style="color:#f87171;"></div>
</div>

<div id="main" style="display:none;">
  <div class="card">
    <h2>🎯 手机远程控制</h2>
    <div>状态：<span id="status" class="badge">--</span></div>
    <div class="small" id="meta" style="margin-top:6px;"></div>
    <div style="margin-top:10px;">
      <button class="green" onclick="sendCmd('start')">▶ 开始</button>
      <button class="yellow" onclick="sendCmd('pause')">⏸ 暂停</button>
      <button class="blue" onclick="sendCmd('resume')">⏯ 继续</button>
      <button class="red" onclick="sendCmd('end')">⏹ 结束</button>
      <button class="gray" onclick="logout()">退出</button>
    </div>
  </div>

  <div class="card">
    <h2>📍 跳转主城坐标</h2>
    <div class="row"><span>服</span><input id="server" value="1279"></div>
    <div class="row"><span>X</span><input id="jx" type="number" value="100"></div>
    <div class="row"><span>Y</span><input id="jy" type="number" value="100"></div>
    <button class="blue" onclick="sendCmd('start')">用此坐标开始</button>
    <button class="gray" onclick="sendCmd('update_jump')">仅同步坐标</button>
  </div>

  <div class="card">
    <h2>🎯 比对中心</h2>
    <div class="row"><span>X</span><input id="cx" type="number" value="100"></div>
    <div class="row"><span>Y</span><input id="cy" type="number" value="100"></div>
    <button class="blue" onclick="sendCmd('update_center')">更新比对中心</button>
    <button class="gray" onclick="sendCmd('clear')">仅清空数据</button>
  </div>

  <div class="card">
    <h2>💎 宝石列表</h2>
    <table>
      <thead><tr><th>X</th><th>Y</th><th>等级</th><th>时间</th><th>操作</th></tr></thead>
      <tbody id="gemBody"><tr><td colspan="5" class="small">暂无数据</td></tr></tbody>
    </table>
  </div>

  <div class="card">
    <h2>📜 最近日志</h2>
    <div id="logs" class="log">等待日志...</div>
  </div>
</div>

<script>
let KEY = localStorage.getItem('remote_key') || '';
let timer = null;

function login() {
  KEY = (KEY || '').trim().toUpperCase();
  if (!KEY) return;
  fetch('/remote_data?key=' + encodeURIComponent(KEY))
    .then(res => res.json().then(d => ({ok: res.ok, d})))
    .then(({ok, d}) => {
      if (!ok || !d.ok) {
        document.getElementById('loginMsg').innerText = d.msg || '验证失败';
        return;
      }
      localStorage.setItem('remote_key', KEY);
      document.getElementById('loginCard').style.display = 'none';
      document.getElementById('main').style.display = 'block';
      refresh();
      timer = setInterval(refresh, 3000);
    })
    .catch(e => document.getElementById('loginMsg').innerText = '连接失败');
}

function doLogin() {
  KEY = document.getElementById('keyInput').value;
  login();
}

function logout() {
  localStorage.removeItem('remote_key');
  location.reload();
}

function sendCmd(action) {
  let payload = {};
  if (action === 'start') {
    payload = {
      server: document.getElementById('server').value,
      my_x: parseInt(document.getElementById('jx').value || 100),
      my_y: parseInt(document.getElementById('jy').value || 100)
    };
  } else if (action === 'update_jump') {
    payload = {
      server: document.getElementById('server').value,
      jump_x: parseInt(document.getElementById('jx').value || 100),
      jump_y: parseInt(document.getElementById('jy').value || 100)
    };
  } else if (action === 'update_center') {
    payload = {
      center_x: parseInt(document.getElementById('cx').value || 100),
      center_y: parseInt(document.getElementById('cy').value || 100)
    };
  }
  fetch('/remote_cmd', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({key: KEY, action: action, payload: payload})
  }).then(res => res.json()).then(d => {
    if (!d.ok) alert(d.msg || '失败');
    else refresh();
  });
}

function markMined(x, y) {
  if (!confirm(`标记去挖掘 (${x}, ${y})？`)) return;
  fetch('/remote_cmd', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({key: KEY, action: 'mark_mined', payload: {x, y}})
  }).then(() => refresh());
}

function refresh() {
  fetch('/remote_data?key=' + encodeURIComponent(KEY))
    .then(res => res.json())
    .then(d => {
      if (!d.ok) return;
      const f = d.feedback || {};
      const st = document.getElementById('status');
      const text = f.status || '等待电脑上报...';
      st.innerText = text;
      st.className = 'badge ' + (f.is_running ? 'running' : 'stopped');

      document.getElementById('meta').innerText =
        `区服:${f.server || '-'} 坐标:${f.x || '-'},${f.y || '-'} 中心:${f.center_x || '-'},${f.center_y || '-'} 宝石:${f.gem_count || 0} 更新:${f.time || '-'}`;

      if (!document.getElementById('jx').value && f.x) {
        document.getElementById('jx').value = f.x;
        document.getElementById('jy').value = f.y;
        document.getElementById('cx').value = f.center_x || f.x;
        document.getElementById('cy').value = f.center_y || f.y;
      }

      const tbody = document.getElementById('gemBody');
      const coords = f.coords || [];
      if (!coords.length) {
        tbody.innerHTML = '<tr><td colspan="5" class="small">暂无数据</td></tr>';
      } else {
        tbody.innerHTML = coords.map(g => `<tr>
          <td>${g.x}</td><td>${g.y}</td><td>Lv.${g.level || 1}</td><td>${g.time || ''}</td>
          <td><button class="gray" style="padding:4px 6px;font-size:12px;" onclick="markMined(${g.x},${g.y})">挖掘</button></td>
        </tr>`).join('');
      }

      const logs = f.logs || [];
      document.getElementById('logs').innerText = logs.length ? logs.join('\\n') : '暂无日志...';
    });
}

window.onload = function() {
  if (KEY) {
    document.getElementById('keyInput').value = KEY;
    login();
  }
};
</script>
</body>
</html>"""
    return Response(html, mimetype="text/html")

@app.route("/admin")
def admin():
    if request.args.get("pwd") != ADMIN_PWD:
        return "密码错误", 401
    db = load()
    html = "<h2>卡密列表</h2><ul>"
    for k, v in db["keys"].items():
        exp = time.strftime("%Y-%m-%d %H:%M", time.localtime(v["expire"]))
        html += f"<li>{k} (到期: {exp})</li>"
    html += "</ul><h2>在线反馈</h2><table border=1 cellpadding=5><tr><th>卡密</th><th>时间</th><th>状态</th><th>区服</th><th>坐标</th><th>宝石数</th></tr>"
    for k, v in db["feedback"].items():
        html += f"<tr><td>{k}</td><td>{v.get('time','')}</td><td>{v.get('status','')}</td><td>{v.get('server','')}</td><td>{v.get('x','')},{v.get('y','')}</td><td>{v.get('gem_count',0)}</td></tr>"
    html += "</table><p><a href='/remote'>打开手机控制页</a></p>"
    return html

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port)
