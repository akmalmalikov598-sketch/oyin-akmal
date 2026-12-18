// AR Shooter - bitta fayl: server + klient sahifa
// Render: Build command: npm install express socket.io
//         Start command: node server.js
//         Health check path: /health

const http = require("http");
const express = require("express");
const { Server } = require("socket.io");

const PORT = process.env.PORT || 3000;
const MAX_PLAYERS = 10;
const MAX_HP = 100;
const DAMAGE = 25;
const MAG = 12;
const FIRE_COOLDOWN = 150;
const RELOAD_MS = 1500;
const RANGE = 120;
const RESPAWN_MS = 3000;
const HIT_RADIUS = 0.8;
const ARENA = 35;
const KILL_LIMIT = 15;

const rooms = new Map();

const app = express();
app.get("/health", (req, res) => res.json({ ok: true, rooms: rooms.size }));
app.get("/", (req, res) => res.type("html").send(HTML_PAGE));

const server = http.createServer(app);
const io = new Server(server, { cors: { origin: process.env.CORS_ORIGIN || "*" } });

const num = v => (Number.isFinite(+v) ? +v : 0);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

function randomCode() {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  let code;
  do {
    code = "";
    for (let i = 0; i < 5; i++) code += chars[Math.floor(Math.random() * chars.length)];
  } while (rooms.has(code));
  return code;
}

function randomSpawn() {
  return { x: (Math.random() * 2 - 1) * ARENA, y: 0, z: (Math.random() * 2 - 1) * ARENA };
}

function makePlayer(id, name, team) {
  return {
    id,
    name: String(name || "Player").slice(0, 16),
    team,
    hp: MAX_HP,
    kills: 0,
    deaths: 0,
    dead: false,
    respawnAt: 0,
    ammo: MAG,
    reloading: false,
    lastShot: 0,
    pos: randomSpawn(),
    ry: 0,
  };
}

function publicPlayer(p) {
  return {
    id: p.id, name: p.name, team: p.team, hp: p.hp, kills: p.kills, deaths: p.deaths,
    dead: p.dead, ammo: p.ammo, reloading: p.reloading, pos: p.pos, ry: p.ry,
  };
}

function roomInfo(room) {
  return {
    code: room.code,
    mode: room.mode,
    hostId: room.hostId,
    started: room.started,
    players: [...room.players.values()].map(publicPlayer),
  };
}

function sendRoom(room) {
  io.to(room.code).emit("room", roomInfo(room));
}

function teamFor(room) {
  if (room.mode !== "tdm") return null;
  let a = 0;
  let b = 0;
  for (const p of room.players.values()) {
    if (p.team === "A") a++;
    else b++;
  }
  return a <= b ? "A" : "B";
}

function raySphere(o, d, c, r) {
  const Lx = c.x - o.x, Ly = c.y - o.y, Lz = c.z - o.z;
  const tca = Lx * d.x + Ly * d.y + Lz * d.z;
  if (tca < 0) return null;
  const d2 = Lx * Lx + Ly * Ly + Lz * Lz - tca * tca;
  if (d2 > r * r) return null;
  const t = tca - Math.sqrt(r * r - d2);
  return t >= 0 ? t : null;
}

function scoreboard(room) {
  return [...room.players.values()]
    .sort((a, b) => b.kills - a.kills || a.deaths - b.deaths)
    .map(p => ({ name: p.name, team: p.team, kills: p.kills, deaths: p.deaths }));
}

function winnerOf(room) {
  if (room.mode === "tdm") {
    const k = { A: 0, B: 0 };
    for (const p of room.players.values()) if (p.team) k[p.team] += p.kills;
    if (k.A >= KILL_LIMIT) return "Jamoa A";
    if (k.B >= KILL_LIMIT) return "Jamoa B";
    return null;
  }
  for (const p of room.players.values()) {
    if (p.kills >= KILL_LIMIT) return p.name;
  }
  return null;
}

function endGame(room, winner) {
  room.started = false;
  for (const p of room.players.values()) {
    p.dead = false;
    p.hp = MAX_HP;
  }
  io.to(room.code).emit("gameover", { winner, scoreboard: scoreboard(room) });
  sendRoom(room);
}

function applyHit(room, shooter, target) {
  target.hp = Math.max(0, target.hp - DAMAGE);
  io.to(room.code).emit("hit", { shooterId: shooter.id, targetId: target.id, hp: target.hp });
  if (target.hp > 0) return;
  target.dead = true;
  target.deaths++;
  target.respawnAt = Date.now() + RESPAWN_MS;
  shooter.kills++;
  io.to(room.code).emit("kill", { killerId: shooter.id, victimId: target.id });
  const winner = winnerOf(room);
  if (winner) endGame(room, winner);
}

function reload(room, p) {
  if (p.reloading || p.ammo >= MAG) return;
  p.reloading = true;
  setTimeout(() => {
    p.reloading = false;
    p.ammo = MAG;
  }, RELOAD_MS);
}

function leaveRoom(socket) {
  const code = socket.data.code;
  if (!code) return;
  const room = rooms.get(code);
  socket.leave(code);
  socket.data.code = null;
  if (!room) return;
  room.players.delete(socket.id);
  if (room.players.size === 0) {
    rooms.delete(code);
    return;
  }
  if (room.hostId === socket.id) room.hostId = room.players.keys().next().value;
  sendRoom(room);
}

function joinRoom(socket, room, name) {
  const p = makePlayer(socket.id, name, teamFor(room));
  room.players.set(socket.id, p);
  socket.data.code = room.code;
  socket.join(room.code);
  sendRoom(room);
}

io.on("connection", socket => {
  socket.data.code = null;

  socket.on("create", ({ name, mode } = {}, ack) => {
    leaveRoom(socket);
    const code = randomCode();
    const room = {
      code,
      mode: mode === "tdm" ? "tdm" : "ffa",
      hostId: socket.id,
      started: false,
      players: new Map(),
    };
    rooms.set(code, room);
    joinRoom(socket, room, name);
    if (ack) ack({ ok: true, code });
  });

  socket.on("join", ({ code, name } = {}, ack) => {
    const room = rooms.get(String(code || "").toUpperCase());
    if (!room) return ack && ack({ ok: false, error: "Xona topilmadi" });
    if (room.players.size >= MAX_PLAYERS) return ack && ack({ ok: false, error: "Xona to'lgan" });
    leaveRoom(socket);
    joinRoom(socket, room, name);
    if (ack) ack({ ok: true, code: room.code });
  });

  socket.on("start", () => {
    const room = rooms.get(socket.data.code);
    if (!room || room.hostId !== socket.id || room.started) return;
    room.started = true;
    let i = 0;
    for (const p of room.players.values()) {
      Object.assign(p, {
        hp: MAX_HP, kills: 0, deaths: 0, dead: false,
        ammo: MAG, reloading: false, pos: randomSpawn(),
      });
      p.team = room.mode === "tdm" ? (i++ % 2 ? "B" : "A") : null;
    }
    sendRoom(room);
  });

  socket.on("move", ({ x, y, z, ry } = {}) => {
    const room = rooms.get(socket.data.code);
    const p = room && room.players.get(socket.id);
    if (!p || p.dead || !room.started) return;
    p.pos = {
      x: clamp(num(x), -ARENA, ARENA),
      y: clamp(num(y), 0, 5),
      z: clamp(num(z), -ARENA, ARENA),
    };
    p.ry = num(ry);
  });

  socket.on("shoot", ({ dx, dy, dz } = {}) => {
    const room = rooms.get(socket.data.code);
    const shooter = room && room.players.get(socket.id);
    if (!shooter || !room.started || shooter.dead || shooter.reloading) return;

    const now = Date.now();
    if (shooter.ammo <= 0 || now - shooter.lastShot < FIRE_COOLDOWN) return;

    let d = { x: num(dx), y: num(dy), z: num(dz) };
    const len = Math.hypot(d.x, d.y, d.z);
    if (len < 1e-6) return;
    d = { x: d.x / len, y: d.y / len, z: d.z / len };

    shooter.lastShot = now;
    shooter.ammo -= 1;
    const origin = { x: shooter.pos.x, y: shooter.pos.y + 1.2, z: shooter.pos.z };

    let best = null;
    for (const target of room.players.values()) {
      if (target.id === shooter.id || target.dead) continue;
      if (room.mode === "tdm" && target.team === shooter.team) continue;
      const t = raySphere(origin, d, { x: target.pos.x, y: target.pos.y + 1, z: target.pos.z }, HIT_RADIUS);
      if (t !== null && t <= RANGE && (!best || t < best.t)) best = { t, target };
    }

    const dist = best ? best.t : RANGE;
    const end = { x: origin.x + d.x * dist, y: origin.y + d.y * dist, z: origin.z + d.z * dist };
    io.to(room.code).emit("shot", { shooterId: shooter.id, from: origin, to: end });

    if (best) applyHit(room, shooter, best.target);
    if (room.started && shooter.ammo === 0) reload(room, shooter);
  });

  socket.on("reload", () => {
    const room = rooms.get(socket.data.code);
    const p = room && room.players.get(socket.id);
    if (!p || !room.started || p.dead) return;
    reload(room, p);
  });

  socket.on("disconnect", () => leaveRoom(socket));
});

// 10 marta/sekund: o'lganlarni tiriltirish va xonaga holatni yuborish
setInterval(() => {
  const now = Date.now();
  for (const room of rooms.values()) {
    if (room.started) {
      for (const p of room.players.values()) {
        if (p.dead && now >= p.respawnAt) {
          p.dead = false;
          p.hp = MAX_HP;
          p.ammo = MAG;
          p.reloading = false;
          p.pos = randomSpawn();
        }
      }
    }
    io.to(room.code).emit("players", { players: [...room.players.values()].map(publicPlayer) });
  }
}, 100);

server.listen(PORT, () => console.log("AR Shooter listening on " + PORT));

// ================= KLIENT SAHIFA =================
const HTML_PAGE = `<!DOCTYPE html>
<html lang="uz">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>AR Shooter</title>
<style>
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden;background:#000;font-family:Arial,sans-serif;color:#fff;touch-action:none;user-select:none;-webkit-user-select:none}
#cam,#gl{position:fixed;left:0;top:0;width:100%;height:100%}
#cam{object-fit:cover;background:#111}
#gl{pointer-events:none}
.panel{position:fixed;background:rgba(10,12,20,.85);border:1px solid #334;border-radius:12px;padding:12px}
#lobby{left:50%;top:50%;transform:translate(-50%,-50%);width:min(92vw,380px);z-index:10}
h1{margin:0 0 10px;font-size:22px;color:#ffd166}
input,select,button{font-size:16px;padding:10px;border-radius:8px;border:1px solid #445;background:#1a1f2e;color:#fff;width:100%;margin:4px 0;box-sizing:border-box}
button{background:#2b6cff;border:none;font-weight:bold;cursor:pointer}
.row{display:flex;gap:6px}
.row>*{flex:1;width:auto}
#roomCode{font-size:28px;letter-spacing:4px;text-align:center;color:#ffd166;margin:6px 0}
#plist{font-size:14px;max-height:120px;overflow:auto;margin:8px 0}
#waitTxt{font-size:13px;color:#aab}
#lobbyErr{color:#ff7070;font-size:13px;min-height:16px}
#hud{left:10px;top:10px;width:220px;z-index:5;display:none}
#hpbar{height:14px;background:#333;border-radius:7px;overflow:hidden}
#hp{height:100%;width:100%;background:#2ecc71;transition:width .15s}
#stats{margin-top:6px;font-size:15px;text-shadow:0 1px 2px #000}
#score{right:10px;top:10px;z-index:5;display:none;min-width:190px;font-size:13px}
#cross{position:fixed;left:50%;top:50%;width:26px;height:26px;margin:-13px 0 0 -13px;z-index:5;display:none;pointer-events:none}
#cross:before,#cross:after{content:"";position:absolute;background:#fff;box-shadow:0 0 2px #000}
#cross:before{left:12px;top:0;width:2px;height:26px}
#cross:after{top:12px;left:0;height:2px;width:26px}
#cross.hit:before,#cross.hit:after{background:#ff4d4d}
#feed{right:10px;bottom:150px;z-index:5;font-size:14px;text-align:right;display:none;pointer-events:none;text-shadow:0 1px 2px #000}
#mini{left:10px;bottom:10px;width:120px;height:120px;z-index:5;border-radius:8px;border:1px solid #445;background:rgba(0,0,0,.4);display:none}
#dead{position:fixed;left:50%;top:45%;transform:translate(-50%,-50%);z-index:7;font-size:24px;font-weight:bold;text-shadow:0 2px 4px #000;display:none}
#msg{position:fixed;left:50%;top:30%;transform:translate(-50%,-50%);z-index:8;font-size:22px;font-weight:bold;text-shadow:0 2px 4px #000;display:none;text-align:center;width:90%}
#controls{position:fixed;left:0;top:0;width:100%;height:100%;z-index:6;display:none;pointer-events:none}
.btn{position:absolute;width:76px;height:76px;border-radius:50%;background:rgba(255,255,255,.22);border:2px solid rgba(255,255,255,.5);color:#fff;font-weight:bold;pointer-events:auto;padding:0;font-size:14px;width:auto}
</style>
</head>
<body>
<video id="cam" autoplay playsinline muted></video>
<canvas id="gl"></canvas>

<div id="lobby" class="panel">
  <h1>AR Shooter</h1>
  <div id="pre">
    <input id="name" placeholder="Ismingiz" maxlength="16">
    <select id="mode">
      <option value="ffa">Free For All</option>
      <option value="tdm">Team Deathmatch</option>
    </select>
    <button id="btnCreate">Xona yaratish</button>
    <div class="row">
      <input id="codeInput" placeholder="Xona kodi" maxlength="5">
      <button id="btnJoin">Qo'shilish</button>
    </div>
  </div>
  <div id="roomView" style="display:none">
    <div>Xona kodi:</div>
    <div id="roomCode"></div>
    <div id="modeTxt" style="font-size:13px"></div>
    <div id="plist"></div>
    <div id="waitTxt"></div>
    <button id="btnStart" style="display:none">O'yinni boshlash</button>
  </div>
  <div id="lobbyErr"></div>
</div>

<div id="hud" class="panel">
  <div id="hpbar"><div id="hp"></div></div>
  <div id="stats"></div>
</div>
<div id="score" class="panel"></div>
<div id="cross"></div>
<div id="feed"></div>
<canvas id="mini" width="240" height="240"></canvas>
<div id="dead">Qayta tirilish...</div>
<div id="msg"></div>

<div id="controls">
  <button class="btn" id="btnFire" style="right:24px;bottom:40px;width:96px;height:96px;font-size:18px">OTISH</button>
  <button class="btn" id="btnReload" style="right:136px;bottom:40px">R</button>
  <button class="btn" id="btnJump" style="right:24px;bottom:150px">JUMP</button>
</div>

<script src="/socket.io/socket.io.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
const $ = id => document.getElementById(id);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const clampPitch = v => clamp(v, -1.2, 1.2);
const desktop = matchMedia("(pointer:fine)").matches;

const ARENA = 35, EYE = 1.6, SPEED = 6, JUMP_V = 7, GRAV = 20, FIRE_GAP = 150;

const socket = io();
let myId = null, room = null, me = null, lastPlayers = [];
let inGame = false, wasDead = false;
const remote = new Map();
let myPos = { x: 0, y: 0, z: 0 };
let vy = 0, onGround = true;
let yawBase = 0, pitchBase = 0;
const gyro = { a0: null, b0: null, dy: 0, dp: 0, on: false };
const touchStick = { active: false, id: null, ox: 0, oy: 0, sx: 0, sy: 0 };
const touchLook = { active: false, id: null, lx: 0, ly: 0 };
const keys = {};
let firing = false, lastFire = 0, camStarted = false;

/* ---------- three.js overlay ---------- */
const renderer = new THREE.WebGLRenderer({ canvas: $("gl"), alpha: true, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.setClearColor(0x000000, 0);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, 0.05, 300);
camera.rotation.order = "YXZ";
scene.add(new THREE.AmbientLight(0xffffff, 0.7));
const sun = new THREE.DirectionalLight(0xffffff, 0.8);
sun.position.set(20, 40, 10);
scene.add(sun);

const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(ARENA * 2, ARENA * 2),
  new THREE.MeshBasicMaterial({ color: 0x00ffaa, transparent: true, opacity: 0.12 })
);
floor.rotation.x = -Math.PI / 2;
scene.add(floor);
scene.add(new THREE.GridHelper(ARENA * 2, 20, 0x00ffaa, 0x00ffaa));

function seeded(seed) { return () => (seed = (seed * 16807) % 2147483647) / 2147483647; }
const rnd = seeded(42);
const coverMat = new THREE.MeshLambertMaterial({ color: 0x667788 });
for (let i = 0; i < 25; i++) {
  const w = 2 + rnd() * 3, h = 1.5 + rnd() * 2, d = 2 + rnd() * 3;
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), coverMat);
  m.position.set((rnd() * 2 - 1) * (ARENA - 4), h / 2, (rnd() * 2 - 1) * (ARENA - 4));
  scene.add(m);
}

function avatarColor(p) {
  if (p.team === "A") return 0xff4d4d;
  if (p.team === "B") return 0x4d9dff;
  let h = 0;
  for (const c of p.id) h = (h * 31 + c.charCodeAt(0)) % 360;
  return new THREE.Color().setHSL(h / 360, 0.8, 0.55);
}

function makeAvatar(color) {
  const g = new THREE.Group();
  const mat = new THREE.MeshLambertMaterial({ color });
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.35, 1.2, 12), mat);
  body.position.y = 0.9;
  g.add(body);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.3, 12, 12), mat);
  head.position.y = 1.75;
  g.add(head);
  scene.add(g);
  return g;
}

function tracer(a, b) {
  const geo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(a.x, a.y, a.z),
    new THREE.Vector3(b.x, b.y, b.z),
  ]);
  const mat = new THREE.LineBasicMaterial({ color: 0xffe08a, transparent: true, opacity: 0.8 });
  const line = new THREE.Line(geo, mat);
  scene.add(line);
  setTimeout(() => { scene.remove(line); geo.dispose(); mat.dispose(); }, 80);
}

/* ---------- camera background ---------- */
function ensureCamera() {
  if (camStarted) return;
  camStarted = true;
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    $("cam").style.background = "linear-gradient(#0b1a2a,#1d2b1d)";
    return;
  }
  navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false })
    .then(s => { $("cam").srcObject = s; $("cam").play(); })
    .catch(() => {
      $("cam").style.background = "linear-gradient(#0b1a2a,#1d2b1d)";
      setMsg("Kamera ochilmadi, oddiy fon rejimida davom etamiz", 2500);
    });
}

/* ---------- gyroscope aiming (iOS needs permission on a tap) ---------- */
async function ensureGyro() {
  if (gyro.on) return;
  gyro.on = true;
  try {
    if (typeof DeviceOrientationEvent !== "undefined" && typeof DeviceOrientationEvent.requestPermission === "function") {
      const r = await DeviceOrientationEvent.requestPermission();
      if (r !== "granted") return;
    }
  } catch (e) { return; }
  addEventListener("deviceorientation", onOrient);
}

function onOrient(e) {
  if (e.alpha == null || e.beta == null) return;
  if (gyro.a0 === null) { gyro.a0 = e.alpha; gyro.b0 = e.beta; }
  let da = e.alpha - gyro.a0;
  if (da > 180) da -= 360;
  if (da < -180) da += 360;
  gyro.dy = da * Math.PI / 180;
  gyro.dp = (e.beta - gyro.b0) * Math.PI / 180;
}

/* ---------- aim / movement helpers ---------- */
const currentYaw = () => yawBase + gyro.dy;
const currentPitch = () => clampPitch(pitchBase + gyro.dp);

function aimDir() {
  const yaw = currentYaw(), pitch = currentPitch();
  return { x: -Math.sin(yaw) * Math.cos(pitch), y: Math.sin(pitch), z: -Math.cos(yaw) * Math.cos(pitch) };
}

function doFire() {
  if (!inGame || !me || me.dead || me.ammo <= 0 || me.reloading) return;
  const now = performance.now();
  if (now - lastFire < FIRE_GAP) return;
  lastFire = now;
  const d = aimDir();
  socket.emit("shoot", { dx: d.x, dy: d.y, dz: d.z });
}

function doReload() { if (inGame) socket.emit("reload"); }
function doJump() { if (inGame && onGround && me && !me.dead) { vy = JUMP_V; onGround = false; } }

/* ---------- input ---------- */
addEventListener("keydown", e => {
  keys[e.code] = true;
  if (e.code === "KeyR") doReload();
  if (e.code === "Space") { e.preventDefault(); doJump(); }
});
addEventListener("keyup", e => { keys[e.code] = false; });

document.addEventListener("mousemove", e => {
  if (!document.pointerLockElement) return;
  yawBase -= e.movementX * 0.002;
  pitchBase = clampPitch(pitchBase - e.movementY * 0.002);
});
document.addEventListener("mousedown", e => {
  if (!desktop || !inGame || e.target.closest(".btn")) return;
  if (!document.pointerLockElement) { document.body.requestPointerLock(); return; }
  firing = true;
});
document.addEventListener("mouseup", () => { firing = false; });

document.addEventListener("touchstart", e => {
  if (!inGame || (e.target.closest && e.target.closest(".btn"))) return;
  for (const t of e.changedTouches) {
    if (t.clientX < innerWidth / 2 && !touchStick.active) {
      Object.assign(touchStick, { active: true, id: t.identifier, ox: t.clientX, oy: t.clientY, sx: 0, sy: 0 });
    } else if (!touchLook.active) {
      Object.assign(touchLook, { active: true, id: t.identifier, lx: t.clientX, ly: t.clientY });
    }
  }
  e.preventDefault();
}, { passive: false });

document.addEventListener("touchmove", e => {
  for (const t of e.changedTouches) {
    if (touchStick.active && t.identifier === touchStick.id) {
      const dx = t.clientX - touchStick.ox, dy = t.clientY - touchStick.oy;
      const len = Math.hypot(dx, dy) || 1;
      const k = Math.min(len, 60) / 60;
      touchStick.sx = dx / len * k;
      touchStick.sy = dy / len * k;
    }
    if (touchLook.active && t.identifier === touchLook.id) {
      yawBase -= (t.clientX - touchLook.lx) * 0.005;
      pitchBase = clampPitch(pitchBase - (t.clientY - touchLook.ly) * 0.005);
      touchLook.lx = t.clientX;
      touchLook.ly = t.clientY;
    }
  }
  e.preventDefault();
}, { passive: false });

function endTouch(e) {
  for (const t of e.changedTouches) {
    if (touchStick.active && t.identifier === touchStick.id) {
      touchStick.active = false; touchStick.sx = 0; touchStick.sy = 0;
    }
    if (touchLook.active && t.identifier === touchLook.id) touchLook.active = false;
  }
}
document.addEventListener("touchend", endTouch);
document.addEventListener("touchcancel", endTouch);

function bindHold(el, onDown, onUp) {
  el.addEventListener("pointerdown", e => { e.preventDefault(); onDown(); });
  for (const ev of ["pointerup", "pointerleave", "pointercancel"]) el.addEventListener(ev, onUp);
}
bindHold($("btnFire"), () => { firing = true; }, () => { firing = false; });
bindHold($("btnReload"), doReload, () => {});
bindHold($("btnJump"), doJump, () => {});

/* ---------- local movement ---------- */
function update(dt) {
  if (!inGame || !me || me.dead) return;
  const yaw = currentYaw();
  let fwd = (keys.KeyW || keys.ArrowUp ? 1 : 0) - (keys.KeyS || keys.ArrowDown ? 1 : 0);
  let side = (keys.KeyD || keys.ArrowRight ? 1 : 0) - (keys.KeyA || keys.ArrowLeft ? 1 : 0);
  fwd -= touchStick.sy;
  side += touchStick.sx;
  const len = Math.hypot(side, fwd);
  if (len > 1) { side /= len; fwd /= len; }

  const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
  const rx = Math.cos(yaw), rz = -Math.sin(yaw);
  myPos.x = clamp(myPos.x + (rx * side + fx * fwd) * SPEED * dt, -ARENA, ARENA);
  myPos.z = clamp(myPos.z + (rz * side + fz * fwd) * SPEED * dt, -ARENA, ARENA);

  vy -= GRAV * dt;
  myPos.y += vy * dt;
  if (myPos.y <= 0) { myPos.y = 0; vy = 0; onGround = true; }
}

function updateCamera() {
  camera.position.set(myPos.x, myPos.y + EYE, myPos.z);
  camera.rotation.set(currentPitch(), currentYaw(), 0);
}

setInterval(() => {
  if (inGame && me && !me.dead) {
    socket.emit("move", { x: myPos.x, y: myPos.y, z: myPos.z, ry: currentYaw() });
  }
}, 100);

/* ---------- networking ---------- */
socket.on("connect", () => { myId = socket.id; });

socket.on("disconnect", () => {
  myId = null;
  room = null;
  leaveGame();
  renderLobby();
  setLobbyErr("Server bilan aloqa uzildi, qayta ulanmoqda...");
});

socket.on("room", r => {
  room = r;
  if (r.started) enterGame(); else leaveGame();
  renderLobby();
});

socket.on("players", d => {
  lastPlayers = d.players;
  const seen = new Set();
  for (const p of d.players) {
    if (p.id === myId) continue;
    seen.add(p.id);
    let r = remote.get(p.id);
    const key = p.team || p.id;
    if (!r || r.key !== key) {
      if (r) scene.remove(r.mesh);
      r = { mesh: makeAvatar(avatarColor(p)), key };
      r.mesh.position.set(p.pos.x, p.pos.y, p.pos.z);
      remote.set(p.id, r);
    }
    r.tx = p.pos.x; r.ty = p.pos.y; r.tz = p.pos.z; r.ry = p.ry;
    r.mesh.visible = !p.dead;
  }
  for (const [id, r] of remote) {
    if (!seen.has(id)) { scene.remove(r.mesh); remote.delete(id); }
  }

  me = d.players.find(p => p.id === myId) || null;
  if (me && inGame) {
    if (wasDead && !me.dead) myPos = { x: me.pos.x, y: 0, z: me.pos.z };
    wasDead = me.dead;
  }
  updateHud();
  updateScore();
});

socket.on("shot", s => tracer(s.from, s.to));

socket.on("hit", h => {
  if (h.shooterId === myId) {
    $("cross").classList.add("hit");
    setTimeout(() => $("cross").classList.remove("hit"), 120);
  }
});

socket.on("kill", k => { feedAdd(nameOf(k.killerId) + " ➜ " + nameOf(k.victimId)); });

socket.on("gameover", g => { setMsg("O'yin tugadi! G'olib: " + g.winner, 4000); });

/* ---------- lobby ---------- */
function setLobbyErr(t) { $("lobbyErr").textContent = t || ""; }

function renderLobby() {
  const inRoom = !!room;
  $("pre").style.display = inRoom ? "none" : "block";
  $("roomView").style.display = inRoom && !room.started ? "block" : "none";
  $("lobby").style.display = inGame ? "none" : "block";
  if (!inRoom) return;
  $("roomCode").textContent = room.code;
  $("modeTxt").textContent = room.mode === "tdm" ? "Team Deathmatch" : "Free For All";
  $("plist").innerHTML = room.players.map(p =>
    p.name + (p.id === room.hostId ? " 👑" : "") + (p.team ? " [" + p.team + "]" : "")
  ).join("<br>");
  const isHost = room.hostId === myId;
  $("btnStart").style.display = isHost ? "block" : "none";
  $("waitTxt").textContent = isHost ? "Siz hostsiz. Tayyor bo'lganda boshlang." : "Host o'yinni boshlashini kuting...";
}

function myName() { return ($("name").value.trim() || "Player").slice(0, 16); }

$("btnCreate").onclick = () => {
  ensureCamera(); ensureGyro(); setLobbyErr("");
  socket.emit("create", { name: myName(), mode: $("mode").value }, res => {
    if (!res.ok) setLobbyErr(res.error);
  });
};
$("btnJoin").onclick = () => {
  ensureCamera(); ensureGyro(); setLobbyErr("");
  socket.emit("join", { code: $("codeInput").value.trim(), name: myName() }, res => {
    if (!res.ok) setLobbyErr(res.error);
  });
};
$("btnStart").onclick = () => socket.emit("start");

/* ---------- game state ---------- */
function enterGame() {
  if (inGame) return;
  inGame = true;
  const mine = room && room.players.find(p => p.id === myId);
  if (mine) myPos = { x: mine.pos.x, y: 0, z: mine.pos.z };
  vy = 0; onGround = true; wasDead = false;
  $("lobby").style.display = "none";
  $("hud").style.display = "block";
  $("score").style.display = "block";
  $("cross").style.display = "block";
  $("feed").style.display = "block";
  $("mini").style.display = "block";
  $("controls").style.display = "block";
  if (desktop) setMsg("Kursorni qulflash uchun ekranni bosing. Chap tugma - otish.", 4000);
}

function leaveGame() {
  if (!inGame) return;
  inGame = false;
  me = null;
  for (const r of remote.values()) scene.remove(r.mesh);
  remote.clear();
  firing = false;
  if (document.pointerLockElement) document.exitPointerLock();
  for (const id of ["hud", "score", "cross", "feed", "mini", "controls", "dead"]) $(id).style.display = "none";
}

function nameOf(id) {
  if (id === myId) return "Siz";
  const p = lastPlayers.find(x => x.id === id);
  return p ? p.name : "?";
}

function feedAdd(t) {
  const f = $("feed");
  const d = document.createElement("div");
  d.textContent = t;
  f.appendChild(d);
  setTimeout(() => d.remove(), 4000);
}

let msgTimer = null;
function setMsg(t, ms = 2000) {
  const el = $("msg");
  el.textContent = t;
  el.style.display = "block";
  clearTimeout(msgTimer);
  msgTimer = setTimeout(() => { el.style.display = "none"; }, ms);
}

function updateHud() {
  if (!inGame || !me) return;
  $("hp").style.width = clamp(me.hp, 0, 100) + "%";
  $("stats").textContent = "O'q: " + (me.reloading ? "..." : me.ammo) + "/12   K/D: " + me.kills + "/" + me.deaths;
  $("dead").style.display = me.dead ? "block" : "none";
}

function updateScore() {
  if (!inGame) return;
  const top = [...lastPlayers].sort((a, b) => b.kills - a.kills || a.deaths - b.deaths).slice(0, 8);
  $("score").innerHTML = "<b>Natijalar</b><br>" + top.map(p =>
    (p.id === myId ? "<b>" : "") + p.name + (p.team ? " [" + p.team + "]" : "") + ": " + p.kills + "/" + p.deaths + (p.id === myId ? "</b>" : "")
  ).join("<br>");
}

const mctx = $("mini").getContext("2d");
function drawMini() {
  const c = $("mini"), s = c.width, k = s / (ARENA * 2);
  mctx.clearRect(0, 0, s, s);
  const toMap = (x, z) => [(x + ARENA) * k, (z + ARENA) * k];
  for (const r of remote.values()) {
    if (!r.mesh.visible) continue;
    const [x, y] = toMap(r.mesh.position.x, r.mesh.position.z);
    mctx.fillStyle = "#ff6b6b";
    mctx.fillRect(x - 4, y - 4, 8, 8);
  }
  const [x, y] = toMap(myPos.x, myPos.z);
  const yaw = currentYaw();
  mctx.strokeStyle = "#fff";
  mctx.lineWidth = 3;
  mctx.beginPath();
  mctx.moveTo(x, y);
  mctx.lineTo(x - Math.sin(yaw) * 18, y - Math.cos(yaw) * 18);
  mctx.stroke();
  mctx.fillStyle = "#fff";
  mctx.beginPath();
  mctx.arc(x, y, 6, 0, Math.PI * 2);
  mctx.fill();
}

/* ---------- main loop ---------- */
let last = performance.now();
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;

  if (firing) doFire();
  update(dt);
  updateCamera();

  for (const r of remote.values()) {
    const m = r.mesh, k = Math.min(1, dt * 10);
    m.position.x += (r.tx - m.position.x) * k;
    m.position.y += (r.ty - m.position.y) * k;
    m.position.z += (r.tz - m.position.z) * k;
    m.rotation.y = r.ry;
  }

  renderer.render(scene, camera);
  if (inGame) drawMini();
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

setInterval(() => { if (inGame) updateHud(); }, 200);

addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

renderLobby();
</script>
</body>
</html>`;
