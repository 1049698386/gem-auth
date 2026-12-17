from flask import Flask, request, jsonify
import os, time, json, random, string

app = Flask(__name__)
ADMIN_PWD = os.environ.get("ADMIN_PWD", "123456")
DB_FILE = "db.json"

def load():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {"keys": {}, "feedback": {}}

def save(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False)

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
    db["keys"][key] = {"expire": time.time() + days * 86400, "created": time.time()}
    save(db)
    return f"生成成功：{key} （有效 {days} 天）"

@app.route("/verify", methods=["POST"])
def verify():
    data = request.json or {}
    key = str(data.get("key", "")).strip().upper()
    db = load()
    info = db["keys"].get(key)
    if not info:
        return jsonify({"ok": False, "msg": "卡密不存在"}), 401
    if time.time() > info["expire"]:
        return jsonify({"ok": False, "msg": "卡密已过期"}), 403
    return jsonify({"ok": True, "msg": "验证通过"})

@app.route("/heartbeat", methods=["POST"])
def heartbeat():
    data = request.json or {}
    key = str(data.get("key", "")).strip().upper()
    db = load()
    info = db["keys"].get(key)
    if not info or time.time() > info["expire"]:
        return jsonify({"ok": False, "msg": "卡密失效"}), 403
    db["feedback"][key] = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": data.get("status", ""),
        "server": data.get("server", ""),
        "x": data.get("x", ""),
        "y": data.get("y", ""),
        "gem_count": data.get("gem_count", 0),
        "logs": data.get("logs", [])[-5:]
    }
    save(db)
    return jsonify({"ok": True})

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
        html += f"<tr><td>{k}</td><td>{v['time']}</td><td>{v['status']}</td><td>{v['server']}</td><td>{v['x']},{v['y']}</td><td>{v['gem_count']}</td></tr>"
    html += "</table>"
    return html

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port)
