import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.161.0/build/three.module.js";

const $=id=>document.getElementById(id);
const socket=io({autoConnect:true});
let token=localStorage.getItem("uza_token")||"",user=null,myId=null,room=null,mode="ffa",map="neon";
let renderer,scene,camera,clock,players=new Map(),avatars=new Map(),cameraStream=null;
let position={x:0,y:0,z:-5,yaw:0,pitch:0},lastMove=0,weapon="rifle",voice=null,peers=new Map();
const toast=(message)=>{$("toast").textContent=message;$("toast").style.display="block";clearTimeout(toast.timer);toast.timer=setTimeout(()=>$("toast").style.display="none",2600);};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function api(path,method="GET",data){
 const res=await fetch(path,{method,headers:{"Content-Type":"application/json",...(token?{Authorization:`Bearer ${token}`}:{})},body:data?JSON.stringify(data):undefined});
 const out=await res.json();if(!res.ok)throw new Error(out.error||"Server xatosi");return out;
}
async function refreshLeaders(){try{const d=await api("/api/leaderboard");$("leaders").innerHTML=d.items.slice(0,5).map((p,i)=>`<div class="leader-row"><span>${i+1}. ${esc(p.username)}</span><b>${p.score}</b></div>`).join("")||"Reyting hali bo‘sh";}catch{$("leaders").textContent="Reyting vaqtincha mavjud emas";}}
refreshLeaders();
document.querySelectorAll(".tab").forEach(btn=>btn.onclick=()=>{
 document.querySelectorAll(".tab").forEach(b=>b.classList.toggle("active",b===btn));
 $("guest-panel").hidden=btn.dataset.tab!=="guest";$("account-panel").hidden=btn.dataset.tab!=="account";
});
async function account(endpoint){
 try{const d=await api(endpoint,"POST",{username:$("account-name").value,password:$("account-password").value});token=d.token;user=d.user;localStorage.setItem("uza_token",token);socket.auth={token};if(socket.connected){socket.disconnect();socket.connect();}toast(`Xush kelibsiz, ${user.username}`);}
 catch(e){toast(e.message);}
}
$("sign-in").onclick=()=>account("/api/login");$("sign-up").onclick=()=>account("/api/register");
socket.on("connect",()=>{$("network").textContent="● ONLINE";$("network").style.color="#7de8b2";myId=socket.id;});
socket.on("disconnect",()=>{$("network").textContent="● RECONNECTING";$("network").style.color="#ff718b";});
socket.on("connect_error",e=>toast(e.message));socket.on("game:error",toast);
socket.on("room:joined",d=>{
 room=d.code;mode=d.mode;map=d.map;$("hud-room").textContent=room;$("invite-link").textContent=`TAKLIF HAVOLASI: ${d.invite}`;
 $("lobby").hidden=true;$("game-ui").hidden=false;history.replaceState({},"",`/?room=${room}`);initWorld();toast("Jang boshlandi!");
});
socket.on("room:state",renderState);
socket.on("player:move",p=>{const old=players.get(p.id);if(old)Object.assign(old,p);});
socket.on("combat:impact",d=>{if(d.targetId===myId)toast(d.eliminated?"ELIMINATSIYA!":"Sizga zarba tegdi.");else if(d.shooterId===myId)toast(d.eliminated?"Nishon yo‘q qilindi!":"Zarba tegdi.");});
socket.on("combat:miss",()=>{});
socket.on("round:ended",d=>showBanner(`G‘OLIB: ${d.winner}`));
socket.on("round:clear",d=>showBanner(`WAVE ${d.round} — CLEAR`));
socket.on("system:message",m=>chatLine("SYSTEM",m));
socket.on("chat:message",m=>chatLine(m.name,m.message));
function showBanner(text){$("round-banner").textContent=text;$("round-banner").hidden=false;setTimeout(()=>$("round-banner").hidden=true,3200);}
function chatLine(name,message){const line=document.createElement("div");line.textContent=`${name}: ${message}`;$("chat-log").append(line);$("chat-log").scrollTop=$("chat-log").scrollHeight;}
$("create-room").onclick=()=>socket.emit("room:create",{name:$("player-name").value,mode:$("mode").value,map:$("map").value});
$("join-room").onclick=()=>socket.emit("room:join",{name:$("player-name").value,code:$("room-code").value});
$("leave").onclick=()=>{stopVoice();socket.emit("room:leave");location.href="/";};
$("respawn").onclick=()=>socket.emit("player:respawn");
$("chat-form").onsubmit=e=>{e.preventDefault();socket.emit("chat:send",{message:$("chat-message").value});$("chat-message").value="";};
const palettes={neon:{floor:0x101d32,accent:0x164d68,wall:0x1a3852},hangar:{floor:0x252e3c,accent:0x526174,wall:0x34445a},desert:{floor:0x554b3d,accent:0x9a7950,wall:0x65533f}};
function initWorld(){
 if(renderer)return;
 renderer=new THREE.WebGLRenderer({canvas:$("world"),antialias:true,alpha:true});renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setSize(innerWidth,innerHeight);renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.xr.enabled=true;
 scene=new THREE.Scene();scene.background=new THREE.Color(0x07111e);scene.fog=new THREE.Fog(0x07111e,24,68);
 camera=new THREE.PerspectiveCamera(72,innerWidth/innerHeight,.1,100);camera.position.set(0,1.65,5);camera.rotation.order="YXZ";
 const hemi=new THREE.HemisphereLight(0xbfeaff,0x172033,2.1);scene.add(hemi);
 const key=new THREE.DirectionalLight(0xffffff,2.5);key.position.set(8,14,7);key.castShadow=true;key.shadow.mapSize.set(1024,1024);scene.add(key);
 const pal=palettes[map]||palettes.neon;
 const floor=new THREE.Mesh(new THREE.PlaneGeometry(52,52),new THREE.MeshStandardMaterial({color:pal.floor,roughness:.9}));floor.rotation.x=-Math.PI/2;floor.position.y=-.06;floor.receiveShadow=true;scene.add(floor);
 const grid=new THREE.GridHelper(50,50,pal.accent,0x26384b);grid.position.y=-.045;scene.add(grid);
 // Cover and industrial architecture.
 for(let i=0;i<34;i++){
   const w=.7+Math.random()*2.2,h=.8+Math.random()*3.5,d=.7+Math.random()*2;
   const mat=new THREE.MeshStandardMaterial({color:pal.wall,roughness:.72,metalness:.22});
   const box=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),mat);
   box.position.set((Math.random()-.5)*38,h/2,-4-Math.random()*38);box.castShadow=true;box.receiveShadow=true;scene.add(box);
   const strip=new THREE.Mesh(new THREE.BoxGeometry(w*.92,.035,.035),new THREE.MeshBasicMaterial({color:pal.accent}));
   strip.position.set(box.position.x,h*.72,box.position.z+d/2+.02);scene.add(strip);
 }
 // Local weapon model.
 const weaponGroup=new THREE.Group();
 const metal=new THREE.MeshStandardMaterial({color:0x25394e,metalness:.8,roughness:.27});
 const body=new THREE.Mesh(new THREE.BoxGeometry(.16,.16,.72),metal);body.position.set(.38,-.28,-.72);weaponGroup.add(body);
 const grip=new THREE.Mesh(new THREE.BoxGeometry(.13,.28,.16),new THREE.MeshStandardMaterial({color:0x101a28}));grip.position.set(.38,-.46,-.45);weaponGroup.add(grip);
 const sight=new THREE.Mesh(new THREE.BoxGeometry(.06,.07,.12),new THREE.MeshBasicMaterial({color:0x5ceaff}));sight.position.set(.38,-.17,-.62);weaponGroup.add(sight);
 camera.add(weaponGroup);scene.add(camera);
 clock=new THREE.Clock();
 renderer.setAnimationLoop(()=>{const dt=clock.getDelta();camera.position.set(position.x,1.65+position.y,position.z);camera.rotation.y=position.yaw;camera.rotation.x=position.pitch;for(const [id,obj] of avatars){const p=players.get(id);if(p){obj.position.lerp(new THREE.Vector3(p.x,p.y,p.z),Math.min(1,dt*9));obj.rotation.y=p.yaw;obj.visible=p.alive;}}renderer.render(scene,camera);});
 addEventListener("resize",()=>{camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight);});
}
function makeAvatar(p){
 const g=new THREE.Group(),mat=new THREE.MeshStandardMaterial({color:p.color,roughness:.5,metalness:.12});
 const torso=new THREE.Mesh(new THREE.CapsuleGeometry(.31,.72,5,10),mat);torso.position.y=.83;torso.castShadow=true;g.add(torso);
 const head=new THREE.Mesh(new THREE.SphereGeometry(.21,16,12),new THREE.MeshStandardMaterial({color:0xe5f1fa,roughness:.65}));head.position.y=1.48;g.add(head);
 const ring=new THREE.Mesh(new THREE.TorusGeometry(.44,.025,7,28),new THREE.MeshBasicMaterial({color:p.color}));ring.rotation.x=Math.PI/2;ring.position.y=.08;g.add(ring);
 scene.add(g);avatars.set(p.id,g);
}
function renderState(state){
 const all=[...state.players,...state.bots],ids=new Set(all.map(p=>p.id));
 for(const [id,obj] of avatars)if(!ids.has(id)){scene.remove(obj);avatars.delete(id);}
 players.clear();all.forEach(p=>{players.set(p.id,p);if(!avatars.has(p.id))makeAvatar(p);});
 $("player-count").textContent=`${state.players.length}/10`;
 $("roster-list").innerHTML=state.players.map(p=>`<div class="operator"><span class="name" style="color:${p.color}">${esc(p.name)}${p.id===myId?" • YOU":""}</span><b>${p.hp} HP</b></div>`).join("");
 const me=state.players.find(p=>p.id===myId);
 if(me){$("hp").textContent=me.hp;$("health-bar").style.width=`${me.hp}%`;$("score").textContent=String(me.score).padStart(4,"0");$("kills").textContent=String(me.kills).padStart(2,"0");if(!me.alive)toast("Qayta jangga kirish uchun ↻ bosing.");}
}
function sendMove(){const now=performance.now();if(now-lastMove<40)return;lastMove=now;socket.emit("player:move",position);}
function fire(){
 if(!camera)return;
 camera.updateMatrixWorld(true);
 const origin=new THREE.Vector3();camera.getWorldPosition(origin);
 const direction=new THREE.Vector3(0,0,-1).applyQuaternion(camera.quaternion).normalize();
 socket.emit("combat:fire",{origin:{x:origin.x,y:origin.y,z:origin.z},direction:{x:direction.x,y:direction.y,z:direction.z},weapon});
 const flash=$("fire");flash.style.filter="brightness(1.7)";setTimeout(()=>flash.style.filter="",80);
}
$("fire").onpointerdown=e=>{e.preventDefault();fire();};
addEventListener("keydown",e=>{
 if(e.code==="Space"){e.preventDefault();fire();}
 const step=.45;if(e.code==="KeyW")position.z-=step;if(e.code==="KeyS")position.z+=step;if(e.code==="KeyA")position.x-=step;if(e.code==="KeyD")position.x+=step;
 if(e.code==="KeyQ")position.yaw+=.08;if(e.code==="KeyE")position.yaw-=.08;camera.rotation.y=position.yaw;sendMove();
});
let touchX=0,touchY=0;
$("world").addEventListener("touchstart",e=>{touchX=e.touches[0].clientX;touchY=e.touches[0].clientY;},{passive:true});
$("world").addEventListener("touchmove",e=>{
 const t=e.touches[0],dx=t.clientX-touchX,dy=t.clientY-touchY;
 position.yaw-=dx*.004;position.pitch=Math.max(-1.1,Math.min(1.1,position.pitch-dy*.003));
 camera.rotation.y=position.yaw;camera.rotation.x=position.pitch;
 position.x=Math.max(-14,Math.min(14,position.x+dx*.008));position.z=Math.max(-24,Math.min(8,position.z+dy*.01));
 touchX=t.clientX;touchY=t.clientY;sendMove();
},{passive:true});
$("camera-mode").onclick=async()=>{
 try{if(!navigator.mediaDevices?.getUserMedia)throw Error();cameraStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"}},audio:false});$("camera-feed").srcObject=cameraStream;$("camera-feed").style.display="block";toast("Kamera fon rejimi yoqildi. Virtual dunyo fizik joyga anchor qilinmaydi.");}
 catch{toast("Kamera uchun HTTPS va ruxsat talab qilinadi.");}
};
$("ar-button").onclick=async()=>{
 try{
  if(!navigator.xr||!await navigator.xr.isSessionSupported("immersive-ar"))throw Error("Bu qurilma WebXR AR ni qo‘llamaydi.");
  const session=await navigator.xr.requestSession("immersive-ar",{optionalFeatures:["local-floor","hit-test","dom-overlay"],domOverlay:{root:document.body}});
  renderer.xr.setReferenceSpaceType("local-floor");await renderer.xr.setSession(session);scene.background=null;
  session.addEventListener("end",()=>{scene.background=new THREE.Color(0x07111e);toast("AR sessiyasi tugadi.");});
  toast("AR sessiyasi ishga tushdi.");
 }catch(e){toast(e.message||"AR ishga tushmadi.");}
};
$("voice-button").onclick=async()=>{
 if(voice){stopVoice();return;}
 try{voice=await navigator.mediaDevices.getUserMedia({audio:true});$("voice-button").textContent="MUTE";for(const p of players.values())if(p.id!==myId)createPeer(p.id,true);toast("Mikrofon yoqildi.");}
 catch{toast("Mikrofon ruxsati berilmadi.");}
};
function createPeer(id,offer){
 if(peers.has(id)||!voice)return;
 const pc=new RTCPeerConnection({iceServers:[{urls:"stun:stun.l.google.com:19302"}]});peers.set(id,pc);
 voice.getTracks().forEach(t=>pc.addTrack(t,voice));
 pc.onicecandidate=e=>{if(e.candidate)socket.emit("voice:signal",{to:id,candidate:e.candidate});};
 pc.ontrack=e=>{let audio=document.getElementById("voice-"+id);if(!audio){audio=document.createElement("audio");audio.id="voice-"+id;audio.autoplay=true;document.body.append(audio);}audio.srcObject=e.streams[0];};
 if(offer)pc.createOffer().then(o=>pc.setLocalDescription(o)).then(()=>socket.emit("voice:signal",{to:id,description:pc.localDescription})).catch(()=>{});
}
socket.on("voice:signal",async({from,description,candidate})=>{
 if(!voice)return;let pc=peers.get(from);if(!pc){createPeer(from,false);pc=peers.get(from);}if(!pc)return;
 try{if(description){await pc.setRemoteDescription(description);if(description.type==="offer"){const answer=await pc.createAnswer();await pc.setLocalDescription(answer);socket.emit("voice:signal",{to:from,description:pc.localDescription});}}if(candidate)await pc.addIceCandidate(candidate);}catch(e){console.warn(e);}
});
function stopVoice(){voice?.getTracks().forEach(t=>t.stop());voice=null;for(const pc of peers.values())pc.close();peers.clear();document.querySelectorAll('audio[id^="voice-"]').forEach(a=>a.remove());$("voice-button").textContent="VOICE";}
const invite=new URLSearchParams(location.search).get("room");if(invite)$("room-code").value=invite;
