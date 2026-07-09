#!/usr/bin/env python3
"""StadiumMesh — Football Stadium Fan Mesh Platform
Tether Developers Cup 2026 | 3-Track Entry: QVAC + Pears + WDK

A peer-to-peer stadium mesh that connects football fans via local P2P,
AI-powered match predictions, and self-custodial tipping.
"""

import json, os, signal, sys, threading, time, subprocess, socket, struct
import hashlib, hmac, queue, random, base64, textwrap, html, uuid, traceback
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta
from pathlib import Path

# ── Config ──────────────────────────────────────────────────────────────
STADIUM_NAME = os.environ.get("STADIUM_NAME", socket.gethostname().split(".")[0])
STADIUM_ID = hashlib.md5(f"{STADIUM_NAME}:{os.environ.get('STADIUM_PORT','4180')}".encode()).hexdigest()[:8]
BIND_ADDR = os.environ.get("STADIUM_BIND", "0.0.0.0")
BIND_PORT = int(os.environ.get("STADIUM_PORT", "4180"))
WEB_DIR = Path(os.environ.get("STADIUM_WEB_DIR", Path(__file__).parent / "web"))
QVAC_PORT = int(os.environ.get("STADIUM_QVAC_PORT", "4198"))
QVAC_HOST = os.environ.get("STADIUM_QVAC_HOST", "127.0.0.1")
MESH_PORT = int(os.environ.get("STADIUM_MESH_PORT", "4191"))
MESH_ENABLED = os.environ.get("STADIUM_MESH", "1") == "1"
LEAGUE = os.environ.get("STADIUM_LEAGUE", "Premier League")
HOME_TEAM = os.environ.get("STADIUM_HOME_TEAM", "StadiumMesh FC")
AWAY_TEAM = os.environ.get("STADIUM_AWAY_TEAM", "Hash United")
VERSION = "1.0.0"

# ── Stadium State ───────────────────────────────────────────────────────
class StadiumState:
    def __init__(self):
        self.match_active = False
        self.match_start = 0
        self.home_score = 0
        self.away_score = 0
        self.home_team = HOME_TEAM
        self.away_team = AWAY_TEAM
        self.league = LEAGUE
        self.minute = 0
        self.fans_connected = 0
        self.messages = []
        self.predictions = []
        self.tips = []
        self.goals = []
        self.fan_wallets = {}
        self.match_events = []
        self.sse_clients = []
        self.last_goal_time = 0

    def start_match(self, home=None, away=None):
        self.match_active = True
        self.match_start = time.time()
        self.minute = 0
        self.home_score = 0
        self.away_score = 0
        self.goals = []
        self.match_events = []
        if home: self.home_team = home
        if away: self.away_team = away
        self._broadcast({"type": "match_start", "home": self.home_team, "away": self.away_team})
        return True

    def stop_match(self):
        self.match_active = False
        self._broadcast({"type": "match_stop", "home_score": self.home_score, "away_score": self.away_score})
        return True

    def score_goal(self, team, scorer, minute):
        if team == "home":
            self.home_score += 1
        else:
            self.away_score += 1
        goal = {"team": team, "scorer": scorer, "minute": minute, "time": time.time()}
        self.goals.append(goal)
        self.match_events.append({"type": "goal", **goal})
        self.last_goal_time = time.time()
        self._broadcast({"type": "goal", **goal})
        return goal

    def add_message(self, sender, text, category="general"):
        msg = {"id": f"msg_{len(self.messages)}", "sender": sender, "text": text,
               "category": category, "time": time.time()}
        self.messages.append(msg)
        self._broadcast({"type": "message", **msg})
        return msg

    def add_prediction(self, fan, home_pred, away_pred):
        pred = {"fan": fan, "home": home_pred, "away": away_pred, "time": time.time()}
        self.predictions.append(pred)
        return pred

    def add_tip(self, from_fan, to_fan, amount, memo=""):
        tip = {"from": from_fan, "to": to_fan, "amount": amount, "memo": memo, "time": time.time()}
        self.tips.append(tip)
        return tip

    def _broadcast(self, data):
        dead = []
        for q in self.sse_clients:
            try:
                q.put_nowait(data)
            except queue.Full:
                dead.append(q)
        for q in dead:
            try: self.sse_clients.remove(q)
            except: pass

    def status(self):
        return {
            "stadium": STADIUM_NAME, "id": STADIUM_ID, "version": VERSION,
            "league": self.league,
            "match": {
                "active": self.match_active,
                "home_team": self.home_team, "away_team": self.away_team,
                "home_score": self.home_score, "away_score": self.away_score,
                "minute": self.minute, "duration": int(time.time() - self.match_start) if self.match_active else 0,
            },
            "goals": len(self.goals),
            "messages": len(self.messages),
            "predictions": len(self.predictions),
            "tips": len(self.tips),
            "fans_connected": self.fans_connected,
            "qvac": qvac_available,
            "pears": pears_available,
            "wdk": wdk_available,
        }

stadium = StadiumState()
qvac_available = False
pears_available = False
wdk_available = False

# ── QVAC Sidecar Client ─────────────────────────────────────────────────
def _qvac_post(path, data=None):
    try:
        import urllib.request
        body = json.dumps(data or {}).encode() if data else b'{}'
        req = urllib.request.Request(f"http://{QVAC_HOST}:{QVAC_PORT}{path}",
                                     data=body, headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read())
    except Exception as e:
        err = str(e)
        # Provide demo fallback responses when sidecar is unreachable
        if "predict" in path:
            return {"prediction": f"🔮 Demo prediction — Start the QVAC sidecar (cd qvac && node qvac-service.js) for AI-powered predictions"}
        if "classify" in path:
            return {"category": "general"}
        if "rag" in path:
            return {"answer": "Start the QVAC sidecar for RAG queries. The SDK runs Llama 3.2 1B locally."}
        if "wallet" in path:
            return {"id": "demo-wallet", "name": data.get("name", "Fan"), "address": "0x" + "0".join([str(hash(str(data)) % 16) for _ in range(40)])[-40:], "balance": 100}
        if "balance" in path:
            return {"address": data.get("address", "0x0"), "balance": 100}
        if "transfer" in path or "tip-goal" in path:
            return {"success": True, "transaction": {"id": f"demo-{hash(str(data)) % 1000000}", "status": "demo"}}
        if "send" in path:
            return {"success": True, "id": f"demo-{hash(str(data)) % 1000000}"}
        return {"error": err}

def _qvac_get(path):
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://{QVAC_HOST}:{QVAC_PORT}{path}", timeout=5) as resp:
            return json.loads(resp.read())
    except Exception as e:
        return {"error": str(e)}

def qvac_predict(home_team, away_team, context=""):
    return _qvac_post("/qvac/predict", {"homeTeam": home_team, "awayTeam": away_team, "context": context})

def qvac_classify(text):
    return _qvac_post("/qvac/classify", {"text": text})

def qvac_rag(query, docs=None):
    return _qvac_post("/qvac/rag", {"query": query, "documents": docs or []})

def pears_send(topic, message):
    return _qvac_post("/pears/send", {"topic": topic, "message": message})

def pears_messages(topic="stadium-global"):
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://{QVAC_HOST}:{QVAC_PORT}/pears/messages?topic={topic}", timeout=5) as resp:
            return json.loads(resp.read())
    except Exception as e:
        return {"messages": [], "error": str(e)}

def wdk_create_wallet(name):
    return _qvac_post("/wdk/wallet", {"name": name})

def wdk_balance(address):
    return _qvac_post("/wdk/balance", {"address": address})

def wdk_transfer(from_addr, to_addr, amount, memo=""):
    return _qvac_post("/wdk/transfer", {"from": from_addr, "to": to_addr, "amount": amount, "memo": memo})

def wdk_tip_goal(from_addr, player, amount, match_id=""):
    return _qvac_post("/wdk/tip-goal", {"from": from_addr, "player": player, "amount": amount, "matchId": match_id})

def qvac_status():
    return _qvac_get("/status")

# ── Mesh Node (Simplified P2P) ─────────────────────────────────────────
class MeshNode:
    def __init__(self):
        self.peers = {}
        self.socket = None
        self.running = False

    def start(self):
        if not MESH_ENABLED: return
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.settimeout(1.0)
            self.socket.bind(("0.0.0.0", MESH_PORT))
            self.running = True
            t = threading.Thread(target=self._listener, daemon=True)
            t.start()
            t2 = threading.Thread(target=self._heartbeat, daemon=True)
            t2.start()
        except Exception as e:
            print(f"   ⚠ Mesh: {e}")

    def stop(self):
        self.running = False
        if self.socket:
            try: self.socket.close()
            except: pass

    def _listener(self):
        while self.running:
            try:
                data, addr = self.socket.recvfrom(4096)
                msg = json.loads(data.decode())
                peer_id = f"{addr[0]}:{addr[1]}"
                self.peers[peer_id] = {"addr": addr[0], "port": addr[1], "last_seen": time.time(),
                                       "hostname": msg.get("hostname", peer_id),
                                       "stadium": msg.get("stadium", "Unknown")}
                if msg.get("type") == "message":
                    stadium.add_message(msg.get("sender", peer_id), msg.get("text", ""),
                                        msg.get("category", "general"))
            except socket.timeout:
                continue
            except: continue

    def _heartbeat(self):
        while self.running:
            try:
                msg = json.dumps({"type": "heartbeat", "hostname": STADIUM_NAME,
                                  "stadium": STADIUM_NAME, "id": STADIUM_ID}).encode()
                self.socket.sendto(msg, ("255.255.255.255", MESH_PORT))
            except: pass
            time.sleep(15)

    def broadcast_message(self, text, sender="anonymous"):
        if not self.socket: return
        msg = json.dumps({"type": "message", "text": text, "sender": sender}).encode()
        for peer_id, info in self.peers.items():
            try:
                self.socket.sendto(msg, (info["addr"], info["port"]))
            except: pass

    def status(self):
        return {"enabled": MESH_ENABLED, "running": self.running, "peers": len(self.peers),
                "peer_list": [{"id": pid, **info} for pid, info in self.peers.items()]}

mesh = MeshNode()

# ── HTTPServer ──────────────────────────────────────────────────────────
class StadiumHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if os.environ.get("STADIUM_QUIET"): return
        super().log_message(fmt, *args)

    def _json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _html(self, html_str, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html_str.encode())

    def _send_file(self, path):
        try:
            resolved = (WEB_DIR / path).resolve()
            if not str(resolved).startswith(str(WEB_DIR.resolve())):
                return self._json({"error": "Forbidden"}, 403)
            if not resolved.exists():
                return self._json({"error": "Not found"}, 404)
            with open(resolved, "rb") as f:
                self.send_response(200)
                ext = resolved.suffix.lower()
                if ext == ".html": ct = "text/html; charset=utf-8"
                elif ext == ".css": ct = "text/css"
                elif ext == ".js": ct = "application/javascript"
                elif ext == ".png": ct = "image/png"
                elif ext == ".svg": ct = "image/svg+xml"
                elif ext == ".ico": ct = "image/x-icon"
                elif ext == ".json": ct = "application/json"
                else: ct = "application/octet-stream"
                self.send_header("Content-Type", ct)
                self.end_headers()
                self.wfile.write(f.read())
        except: self._json({"error": "Not found"}, 404)

    def _serve_dashboard(self):
        try:
            with open(WEB_DIR / "index.html", "r") as f:
                html_tpl = f.read()
        except:
            self._json({"error": "Dashboard not found"}, 500)
            return
        fmt = {
            "stadium_name": STADIUM_NAME,
            "stadium_id": STADIUM_ID,
            "version": VERSION,
            "home_team": stadium.home_team,
            "away_team": stadium.away_team,
            "league": stadium.league,
            "qvac_status": "active" if qvac_available else "inactive",
            "qvac_class": "badge-green" if qvac_available else "badge-gray",
            "pears_status": "active" if pears_available else "inactive",
            "pears_class": "badge-green" if pears_available else "badge-gray",
            "wdk_status": "active" if wdk_available else "inactive",
            "wdk_class": "badge-green" if wdk_available else "badge-gray",
            "mesh_status": "active" if mesh.running else "inactive",
            "mesh_class": "badge-green" if mesh.running else "badge-gray",
            "stadium_json": json.dumps({
                "name": STADIUM_NAME, "id": STADIUM_ID, "home": stadium.home_team,
                "away": stadium.away_team, "league": stadium.league,
            }),
        }
        # Use manual replace instead of format() to avoid CSS {} conflicts
        html_out = html_tpl
        for key, val in fmt.items():
            html_out = html_out.replace("{" + key + "}", str(val))
        self._html(html_out)

    # ── HTCPCP-inspired endpoints (football theme) ──────────────────────
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        params = parse_qs(parsed.query)

        if path == "/" or path == "":
            s = stadium.status()
            s["protocol"] = "StadiumMesh/1.0"
            s["endpoints"] = ["/", "/dashboard", "/status", "/match/*", "/fan/*",
                              "/qvac/*", "/pears/*", "/wdk/*", "/events", "/static/*"]
            return self._json(s)
        elif path == "/dashboard":
            return self._serve_dashboard()
        elif path == "/status":
            return self._json(stadium.status())
        elif path == "/match/status":
            return self._json(stadium.status()["match"])
        elif path == "/match/goals":
            return self._json({"goals": stadium.goals, "count": len(stadium.goals)})
        elif path == "/match/events":
            return self._json({"events": stadium.match_events[-50:]})
        elif path == "/fan/messages":
            limit = min(int(params.get("limit", [50])[0]), 200)
            return self._json({"messages": stadium.messages[-limit:]})
        elif path == "/fan/predictions":
            return self._json({"predictions": stadium.predictions})
        elif path == "/fan/tips":
            return self._json({"tips": stadium.tips})
        elif path == "/fan/wallets":
            return self._json({"wallets": list(stadium.fan_wallets.values())})
        elif path == "/qvac/status":
            return self._json({"available": qvac_available, "details": qvac_status() if qvac_available else {}})
        elif path == "/pears/status":
            return self._json({"available": pears_available, "details": _qvac_get("/pears/status") if pears_available else {}})
        elif path == "/pears/messages":
            topic = params.get("topic", ["stadium-global"])[0]
            return self._json(pears_messages(topic))
        elif path == "/wdk/status":
            return self._json({"available": wdk_available})
        elif path.startswith("/static/"):
            return self._send_file(path[8:])
        elif path == "/events":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            q = queue.Queue(maxsize=50)
            stadium.sse_clients.append(q)
            try:
                while True:
                    try:
                        data = q.get(timeout=15)
                        self.wfile.write(f"data: {json.dumps(data)}\n\n".encode())
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(": keepalive\n\n".encode())
                        self.wfile.flush()
            except: pass
            finally:
                try: stadium.sse_clients.remove(q)
                except: pass
            return
        else:
            return self._json({"error": "Not found", "path": path}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"
        try: data = json.loads(body) if body else {}
        except: data = {}

        # Match control
        if path == "/match/start":
            r = stadium.start_match(data.get("home"), data.get("away"))
            return self._json({"success": r, "match": stadium.status()["match"]})
        elif path == "/match/stop":
            r = stadium.stop_match()
            return self._json({"success": r})
        elif path == "/match/goal":
            goal = stadium.score_goal(
                data.get("team", "home"),
                data.get("scorer", "Unknown Player"),
                data.get("minute", stadium.minute)
            )
            # Trigger QVAC celebration analysis if available
            if qvac_available:
                t = threading.Thread(target=lambda: qvac_predict(
                    stadium.home_team, stadium.away_team,
                    f"Goal scored by {goal['scorer']} at minute {goal['minute']}"
                ), daemon=True)
                t.start()
            return self._json({"success": True, "goal": goal})
        elif path == "/match/minute":
            stadium.minute = data.get("minute", stadium.minute)
            return self._json({"minute": stadium.minute})

        # Fan actions
        elif path == "/fan/message":
            text = data.get("text", "")
            sender = data.get("sender", "anonymous")
            category = "general"
            if qvac_available and text:
                try:
                    cat_resp = qvac_classify(text)
                    category = cat_resp.get("category", "general")
                except: pass
            msg = stadium.add_message(sender, text, category)
            mesh.broadcast_message(text, sender)
            return self._json({"success": True, "message": msg, "category": category})

        elif path == "/fan/predict":
            pred = stadium.add_prediction(data.get("fan", "anonymous"),
                                           data.get("home", 0), data.get("away", 0))
            return self._json({"success": True, "prediction": pred})

        # QVAC AI
        elif path == "/qvac/predict":
            result = qvac_predict(data.get("homeTeam", stadium.home_team),
                                   data.get("awayTeam", stadium.away_team),
                                   data.get("context", ""))
            return self._json(result)

        elif path == "/qvac/classify":
            result = qvac_classify(data.get("text", ""))
            return self._json(result)

        elif path == "/qvac/rag":
            result = qvac_rag(data.get("query", ""), data.get("documents"))
            return self._json(result)

        # Pears
        elif path == "/pears/send":
            result = pears_send(data.get("topic", "stadium-global"), data)
            return self._json(result)

        # WDK
        elif path == "/wdk/wallet":
            result = wdk_create_wallet(data.get("name", "Fan"))
            return self._json(result)

        elif path == "/wdk/balance":
            result = wdk_balance(data.get("address", ""))
            return self._json(result)

        elif path == "/wdk/transfer":
            result = wdk_transfer(data.get("from", ""), data.get("to", ""),
                                   data.get("amount", 0), data.get("memo", ""))
            return self._json(result)

        elif path == "/wdk/tip-goal":
            result = wdk_tip_goal(data.get("from", ""), data.get("player", ""),
                                   data.get("amount", 0), data.get("matchId", ""))
            return self._json(result)

        else:
            return self._json({"error": "Not found"}, 404)

    do_PUT = do_POST

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

class ThreadedStadiumServer(ThreadingMixIn, HTTPServer):
    allow_reuse_address = True
    daemon_threads = True

# ── Startup ─────────────────────────────────────────────────────────────
def check_qvac_sidecar():
    global qvac_available, pears_available, wdk_available
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://{QVAC_HOST}:{QVAC_PORT}/status", timeout=3) as resp:
            status = json.loads(resp.read())
            qvac_available = status.get("qvac", False)
            pears_available = status.get("pears", {}).get("connected", False)
            wdk_available = status.get("wdk", {}).get("ready", False)
    except:
        pass

def main():
    print(f"""
╔═══════════════════════════════════════════════════╗
║              STADIUMMESH v{VERSION}              ║
║         Football Fan Mesh • AI • Tipping         ║
║     Tether Developers Cup 2026 — 3 Track Entry   ║
╚═══════════════════════════════════════════════════╝
    """, flush=True)

    server = ThreadedStadiumServer((BIND_ADDR, BIND_PORT), StadiumHandler)

    mesh.start()

    print(f"   🏟  Stadium:     {STADIUM_NAME} ({STADIUM_ID})", flush=True)
    print(f"   ⚽  Match:       {stadium.home_team} vs {stadium.away_team}", flush=True)
    print(f"   🌐  Dashboard:   http://localhost:{BIND_PORT}/dashboard", flush=True)
    print(f"   📡  Mesh:        {'enabled' if MESH_ENABLED else 'disabled'} (port {MESH_PORT})", flush=True)

    # Check QVAC sidecar
    print(f"   🔄  Checking QVAC sidecar...", end=" ", flush=True)
    check_qvac_sidecar()
    if qvac_available:
        print(f"QVAC=✓ Pears={'✓' if pears_available else '✗'} WDK={'✓' if wdk_available else '✗'}", flush=True)
    else:
        print(f"init in progress (retrying in background)", flush=True)
        # Retry sidecar check in background
        def _retry_sidecar():
            global qvac_available, pears_available, wdk_available
            for i in range(10):
                time.sleep(5)
                try:
                    import urllib.request
                    with urllib.request.urlopen(f"http://{QVAC_HOST}:{QVAC_PORT}/status", timeout=3) as resp:
                        status = json.loads(resp.read())
                        qvac_available = status.get("qvac", False)
                        pears_available = status.get("pears", {}).get("connected", False)
                        wdk_available = status.get("wdk", {}).get("ready", False)
                    if qvac_available or pears_available or wdk_available:
                        print(f"   ✅ QVAC sidecar connected! QVAC={'✓' if qvac_available else '✗'} Pears={'✓' if pears_available else '✗'} WDK={'✓' if wdk_available else '✗'}", flush=True)
                        return
                except: pass
        t = threading.Thread(target=_retry_sidecar, daemon=True)
        t.start()

    # Also add a periodic health check thread
    def _health_loop():
        global qvac_available, pears_available, wdk_available
        while True:
            time.sleep(15)
            try:
                import urllib.request
                with urllib.request.urlopen(f"http://{QVAC_HOST}:{QVAC_PORT}/status", timeout=3) as resp:
                    status = json.loads(resp.read())
                    qvac_available = status.get("qvac", False) or qvac_available
                    pears_available = status.get("pears", {}).get("connected", False) or pears_available
                    wdk_available = status.get("wdk", {}).get("ready", False) or wdk_available
            except: pass
    threading.Thread(target=_health_loop, daemon=True).start()

    signal.signal(signal.SIGINT, lambda s, f: sys.exit(0))
    signal.signal(signal.SIGTERM, lambda s, f: sys.exit(0))

    try:
        server.serve_forever()
    finally:
        mesh.stop()
        server.server_close()

if __name__ == "__main__":
    main()
