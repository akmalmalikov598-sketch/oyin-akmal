import asyncio
import json
import random
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse

MAX_PLAYERS = 32

players: dict = {}
sockets: dict = {}


async def broadcast_loop():
    while True:
        await asyncio.sleep(0.1)
        if not sockets:
            continue
        snapshot = json.dumps({"type": "snap", "players": list(players.values())})
        dead = []
        for pid, ws in list(sockets.items()):
            try:
                await ws.send_text(snapshot)
            except Exception:
                dead.append(pid)
        for pid in dead:
            sockets.pop(pid, None)
            players.pop(pid, None)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(broadcast_loop())
    yield
    task.cancel()


app = FastAPI(title="UZBEK LIFE RP", lifespan=lifespan)


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return JSONResponse({"ok": True, "players": len(players)})


@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
def index():
    return HTML_PAGE


@app.websocket("/ws")
async def ws_handler(ws: WebSocket):
    await ws.accept()
    if len(players) >= MAX_PLAYERS:
        await ws.send_text(json.dumps({"type": "full"}))
        await ws.close()
        return

    pid = str(random.randint(100000, 999999))
    while pid in players:
        pid = str(random.randint(100000, 999999))
    players[pid] = {"id": pid, "name": "Player", "x": 0.0, "z": 0.0, "ry": 0.0, "speed": 0.0}
    sockets[pid] = ws
    await ws.send_text(json.dumps({"type": "welcome", "id": pid}))

    try:
        while True:
            msg = json.loads(await ws.receive_text())
            if msg.get("type") == "state" and pid in players:
                p = players[pid]
                p["name"] = str(msg.get("name", "Player"))[:16]
                p["x"] = float(msg.get("x", 0))
                p["z"] = float(msg.get("z", 0))
                p["ry"] = float(msg.get("ry", 0))
                p["speed"] = float(msg.get("speed", 0))
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        players.pop(pid, None)
        sockets.pop(pid, None)


HTML_PAGE = """<!DOCTYPE html>
<html lang="uz">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>UZBEK LIFE RP</title>
<style>
html,body{margin:0;height:100%;overflow:hidden;background:#000;font-family:Arial,sans-serif;touch-action:none;user-select:none}
#hud{position:fixed;top:8px;left:8px;color:#fff;background:rgba(0,0,0,.5);padding:8px 10px;border-radius:8px;font-size:14px;z-index:2;line-height:1.5}
#q{position:fixed;top:8px;right:8px;z-index:2}
select{font-size:14px;padding:4px}
#controls{position:fixed;bottom:16px;left:16px;z-index:2}
.pad{display:grid;grid-template-columns:repeat(3,64px);grid-gap:6px}
.btn{width:64px;height:64px;border-radius:12px;background:rgba(255,255,255,.25);color:#fff;display:flex;align-items:center;justify-content:center;font-size:22px}
</style>
</head>
<body>
<div id="hud"></div>
<div id="q"><select id="profile">
<option>ULTRA</option><option>HIGH</option><option>MEDIUM</option><option>LOW</option>
</select></div>
<div id="controls"><div class="pad">
<div></div><div class="btn" data-k="w">&#9650;</div><div></div>
<div class="btn" data-k="a">&#9664;</div><div></div><div class="btn" data-k="d">&#9654;</div>
<div></div><div class="btn" data-k="s">&#9660;</div><div></div>
</div></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
const NAME = (prompt("Ismingiz:", "Player") || "Player").slice(0, 16);

/* ---------- input ---------- */
const keys = {};
const keyMap = { arrowup: "w", arrowdown: "s", arrowleft: "a", arrowright: "d" };
document.addEventListener("keydown", e => { const k = e.key.toLowerCase(); keys[keyMap[k] || k] = true; });
document.addEventListener("keyup", e => { const k = e.key.toLowerCase(); keys[keyMap[k] || k] = false; });
document.querySelectorAll(".btn").forEach(b => {
  const k = b.dataset.k;
  b.addEventListener("pointerdown", () => keys[k] = true);
  b.addEventListener("pointerup", () => keys[k] = false);
  b.addEventListener("pointerleave", () => keys[k] = false);
});

/* ---------- renderer & quality profiles ---------- */
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(innerWidth, innerHeight);
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x87ceeb);
scene.fog = new THREE.Fog(0x87ceeb, 80, 400);
const camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.1, 1000);

const sun = new THREE.DirectionalLight(0xffffff, 1);
sun.position.set(100, 200, 80);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
Object.assign(sun.shadow.camera, { left: -200, right: 200, top: 200, bottom: -200, far: 600 });
sun.shadow.camera.updateProjectionMatrix();
scene.add(sun, new THREE.AmbientLight(0xffffff, 0.5));

const PROFILES = {
  ULTRA:  { pr: 2,    shadows: true,  fog: 400 },
  HIGH:   { pr: 1.5,  shadows: true,  fog: 300 },
  MEDIUM: { pr: 1,    shadows: false, fog: 220 },
  LOW:    { pr: 0.75, shadows: false, fog: 150 }
};
const LEVELS = ["LOW", "MEDIUM", "HIGH", "ULTRA"];
let profileName = "ULTRA";
let auto = true;
let upCount = 0;

function applyProfile(n) {
  profileName = n;
  const p = PROFILES[n];
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, p.pr));
  renderer.shadowMap.enabled = p.shadows;
  sun.castShadow = p.shadows;
  scene.fog.far = p.fog;
  document.getElementById("profile").value = n;
}
applyProfile("ULTRA");

document.getElementById("profile").addEventListener("change", e => {
  auto = false;
  applyProfile(e.target.value);
});

/* ---------- city ---------- */
const ground = new THREE.Mesh(
  new THREE.PlaneGeometry(1200, 1200),
  new THREE.MeshLambertMaterial({ color: 0x555555 })
);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const blocks = [];
for (let i = -6; i <= 6; i++) {
  for (let j = -6; j <= 6; j++) {
    const cx = i * 40, cz = j * 40;
    if (Math.random() < 0.12) {
      const park = new THREE.Mesh(
        new THREE.PlaneGeometry(28, 28),
        new THREE.MeshLambertMaterial({ color: 0x3f8f3f })
      );
      park.rotation.x = -Math.PI / 2;
      park.position.set(cx, 0.02, cz);
      scene.add(park);
      continue;
    }
    const h = 10 + Math.random() * 70;
    const b = new THREE.Mesh(
      new THREE.BoxGeometry(28, h, 28),
      new THREE.MeshLambertMaterial({ color: new THREE.Color().setHSL(Math.random(), 0.2, 0.6) })
    );
    b.position.set(cx, h / 2, cz);
    b.castShadow = true;
    b.receiveShadow = true;
    scene.add(b);
    blocks.push({ x: cx, z: cz, hw: 14 });
  }
}

function blocked(x, z) {
  for (const b of blocks) {
    if (Math.abs(x - b.x) < b.hw + 1.2 && Math.abs(z - b.z) < b.hw + 1.2) return true;
  }
  return false;
}

/* ---------- cars ---------- */
function makeCar(color) {
  const g = new THREE.Group();
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(2, 0.8, 4.2),
    new THREE.MeshLambertMaterial({ color })
  );
  body.position.y = 0.6;
  body.castShadow = true;
  g.add(body);
  const top = new THREE.Mesh(
    new THREE.BoxGeometry(1.8, 0.7, 2),
    new THREE.MeshLambertMaterial({ color: 0x222244 })
  );
  top.position.set(0, 1.25, -0.2);
  g.add(top);
  return g;
}

const me = makeCar(0xff3333);
scene.add(me);
const car = { x: 0, z: 0, ry: 0, v: 0 };

function step(dt) {
  const acc = (keys.w ? 1 : 0) - (keys.s ? 1 : 0);
  const turn = (keys.a ? 1 : 0) - (keys.d ? 1 : 0);
  car.v += acc * 25 * dt;
  if (!acc) car.v *= Math.pow(0.5, dt * 2);
  car.v = Math.max(-12, Math.min(45, car.v));
  car.ry += turn * Math.min(1, Math.abs(car.v) / 15) * 2.2 * dt * Math.sign(car.v || 1);

  const dx = -Math.sin(car.ry) * car.v * dt;
  const dz = -Math.cos(car.ry) * car.v * dt;
  const nx = Math.max(-590, Math.min(590, car.x + dx));
  const nz = Math.max(-590, Math.min(590, car.z + dz));
  if (!blocked(nx, nz)) {
    car.x = nx;
    car.z = nz;
  } else {
    car.v *= -0.3;
  }
}

function updateCamera(dt) {
  const d = 12, h = 5;
  const tx = car.x + Math.sin(car.ry) * d;
  const tz = car.z + Math.cos(car.ry) * d;
  const k = Math.min(1, dt * 6);
  camera.position.x += (tx - camera.position.x) * k;
  camera.position.z += (tz - camera.position.z) * k;
  camera.position.y += (h - camera.position.y) * k;
  camera.lookAt(car.x, 1, car.z);
}

/* ---------- multiplayer ---------- */
const others = new Map();
let myId = null;
let serverFull = false;
let ws = null;

function syncOthers(list) {
  const seen = new Set();
  for (const p of list) {
    if (p.id === myId) continue;
    seen.add(p.id);
    let m = others.get(p.id);
    if (!m) {
      m = makeCar(Math.floor(Math.random() * 0xffffff));
      scene.add(m);
      others.set(p.id, m);
      m.position.set(p.x, 0, p.z);
    }
    m.userData.tx = p.x;
    m.userData.tz = p.z;
    m.userData.try = p.ry;
  }
  for (const [id, m] of others) {
    if (!seen.has(id)) {
      scene.remove(m);
      others.delete(id);
    }
  }
}

function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(proto + "://" + location.host + "/ws");
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.type === "welcome") myId = m.id;
    else if (m.type === "snap") syncOthers(m.players);
    else if (m.type === "full") { serverFull = true; alert("Server to'lgan (32/32)"); }
  };
  ws.onclose = () => {
    myId = null;
    for (const m of others.values()) scene.remove(m);
    others.clear();
    if (!serverFull) setTimeout(connect, 2000);
  };
}
connect();

setInterval(() => {
  if (ws && ws.readyState === 1 && myId) {
    ws.send(JSON.stringify({ type: "state", name: NAME, x: car.x, z: car.z, ry: car.ry, speed: car.v }));
  }
}, 100);

/* ---------- HUD / loop ---------- */
let fps = 60, frames = 0, fpsT = 0, last = performance.now();

function updateHud() {
  document.getElementById("hud").innerHTML =
    "<b>UZBEK LIFE RP</b><br>Ism: " + NAME +
    "<br>Online: " + (others.size + (myId ? 1 : 0)) + "/32" +
    "<br>FPS: " + fps + " | " + profileName + (auto ? " (auto)" : "") +
    "<br>Tezlik: " + Math.round(Math.abs(car.v) * 3.6) + " km/h";
}

function adapt() {
  if (!auto) return;
  const i = LEVELS.indexOf(profileName);
  if (fps < 35 && i > 0) {
    applyProfile(LEVELS[i - 1]);
    upCount = 0;
  } else if (fps >= 58 && i < LEVELS.length - 1) {
    upCount++;
    if (upCount >= 3) { applyProfile(LEVELS[i + 1]); upCount = 0; }
  } else {
    upCount = 0;
  }
}

function loop(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;

  step(dt);
  me.position.set(car.x, 0, car.z);
  me.rotation.y = car.ry;

  for (const m of others.values()) {
    m.position.x += (m.userData.tx - m.position.x) * Math.min(1, dt * 10);
    m.position.z += (m.userData.tz - m.position.z) * Math.min(1, dt * 10);
    m.rotation.y = m.userData.try;
  }

  updateCamera(dt);
  renderer.render(scene, camera);

  frames++;
  fpsT += dt;
  if (fpsT >= 1) {
    fps = Math.round(frames / fpsT);
    frames = 0;
    fpsT = 0;
    adapt();
    updateHud();
  }
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);

window.addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});
</script>
</body>
</html>
"""
