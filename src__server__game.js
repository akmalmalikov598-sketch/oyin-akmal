"use strict";
const crypto=require("crypto");
const MAX=Math.min(10,Math.max(2,Number(process.env.MAX_PLAYERS||10)));
const COLORS=["#61e7ff","#ff6685","#a78bfa","#ffd166","#61e6a8","#fb923c","#f472b6","#a3e635","#38bdf8","#e879f9"];
const MODES=["ffa","teams","zombies"];
const MAPS=["neon","hangar","desert"];
const rooms=new Map();
const clamp=(v,min,max)=>Number.isFinite(Number(v))?Math.max(min,Math.min(max,Number(v))):0;
const code=()=>crypto.randomBytes(3).toString("hex").toUpperCase();

function roomView(room){
  return {code:room.code,mode:room.mode,map:room.map,phase:room.phase,round:room.round,
    players:[...room.players.values()].filter(p=>!p.bot).map(p=>({
      id:p.id,name:p.name,color:p.color,team:p.team,hp:p.hp,alive:p.alive,score:p.score,kills:p.kills,
      x:p.x,y:p.y,z:p.z,yaw:p.yaw,pitch:p.pitch
    })),
    bots:[...room.players.values()].filter(p=>p.bot).map(p=>({
      id:p.id,name:p.name,color:p.color,hp:p.hp,alive:p.alive,x:p.x,y:p.y,z:p.z,yaw:p.yaw
    }))};
}
function emitRoom(io,room){io.to(room.code).emit("room:state",roomView(room));}
function createRoom(io,socket,{name,mode,map,user}){
  const room={code:code(),mode:MODES.includes(mode)?mode:"ffa",map:MAPS.includes(map)?map:"neon",
    players:new Map(),phase:"waiting",round:1,createdAt:Date.now(),roundTimer:null,botTimer:null};
  rooms.set(room.code,room);
  joinRoom(io,socket,room,name,user);
  if(room.mode==="zombies")startBots(io,room);
}
function joinRoom(io,socket,room,name,user){
  if(socket.data.room)leaveRoom(io,socket);
  if(room.players.size>=MAX){socket.emit("game:error","Xona to‘la.");return;}
  const i=room.players.size;
  const p={id:socket.id,userId:user?.sub||null,name:String(user?.name||name||"Guest").replace(/[<>]/g,"").slice(0,18),
    color:COLORS[i%COLORS.length],team:i%2,hp:100,alive:true,score:0,kills:0,x:(Math.random()-.5)*8,y:0,z:-5-Math.random()*3,
    yaw:0,pitch:0,lastMove:0,lastShot:0,bot:false};
  room.players.set(p.id,p);socket.data.room=room.code;socket.join(room.code);
  room.phase="active";
  socket.emit("room:joined",{code:room.code,mode:room.mode,map:room.map,invite:`${process.env.PUBLIC_URL||""}/?room=${room.code}`});
  io.to(room.code).emit("system:message",`${p.name} jangga qo‘shildi.`);
  emitRoom(io,room);
}
function leaveRoom(io,socket){
  const room=rooms.get(socket.data.room);if(!room)return;
  const p=room.players.get(socket.id);
  if(p)io.to(room.code).emit("system:message",`${p.name} xonadan chiqdi.`);
  room.players.delete(socket.id);socket.leave(room.code);delete socket.data.room;
  if(![...room.players.values()].some(p=>!p.bot)){clearInterval(room.botTimer);clearTimeout(room.roundTimer);rooms.delete(room.code);}
  else emitRoom(io,room);
}
function membership(socket){const r=rooms.get(socket.data.room);return r&&r.players.has(socket.id)?{room:r,player:r.players.get(socket.id)}:null;}

function handleSocket(io,socket,stats){
  socket.emit("server:ready",{maxPlayers:MAX});
  socket.on("room:create",data=>createRoom(io,socket,{...(data||{}),user:socket.user}));
  socket.on("room:join",data=>{
    const r=rooms.get(String(data?.code||"").toUpperCase());
    if(!r)return socket.emit("game:error","Bunday xona topilmadi.");
    joinRoom(io,socket,r,data?.name,socket.user);
  });
  socket.on("player:move",data=>{
    const f=membership(socket);if(!f||!data)return;
    const p=f.player,now=Date.now();if(now-p.lastMove<35)return;p.lastMove=now;
    p.x=clamp(data.x,-15,15);p.y=clamp(data.y,0,2.5);p.z=clamp(data.z,-26,10);
    p.yaw=clamp(data.yaw,-Math.PI*8,Math.PI*8);p.pitch=clamp(data.pitch,-1.35,1.35);
    socket.to(f.room.code).volatile.emit("player:move",{
      id:p.id,x:p.x,y:p.y,z:p.z,yaw:p.yaw,pitch:p.pitch
    });
  });
  socket.on("combat:fire",({origin,direction,weapon}={})=>{
    const f=membership(socket);if(!f)return;
    const {room,player:shooter}=f,now=Date.now();
    const cooldown=weapon==="rapid"?120:weapon==="heavy"?650:260;
    if(!shooter.alive||now-shooter.lastShot<cooldown)return;
    shooter.lastShot=now;
    const o=origin||{x:shooter.x,y:1.45,z:shooter.z};
    let d=direction||{x:Math.sin(shooter.yaw),y:0,z:-Math.cos(shooter.yaw)};
    const len=Math.hypot(Number(d.x)||0,Number(d.y)||0,Number(d.z)||0)||1;
    d={x:d.x/len,y:d.y/len,z:d.z/len};
    let best=null,bestT=Infinity;
    for(const target of room.players.values()){
      if(target.id===shooter.id||!target.alive)continue;
      if(room.mode==="teams"&&!target.bot&&target.team===shooter.team)continue;
      const cx=target.x-o.x,cy=(target.y+1.0)-o.y,cz=target.z-o.z;
      const t=cx*d.x+cy*d.y+cz*d.z;if(t<0||t>35)continue;
      const px=cx-t*d.x,py=cy-t*d.y,pz=cz-t*d.z;
      const radius=target.bot?.65:.62;
      if(px*px+py*py+pz*pz<radius*radius&&t<bestT){best=target;bestT=t;}
    }
    if(!best){socket.emit("combat:miss");return;}
    const damage=weapon==="heavy"?60:weapon==="rapid"?12:25;
    best.hp=Math.max(0,best.hp-damage);
    const eliminated=best.hp===0;
    if(eliminated){
      best.alive=false;shooter.score+=best.bot?40:100;
      if(!best.bot)shooter.kills++;
      stats?.add(shooter.name,{score:best.bot?40:100,kills:best.bot?0:1}).catch(()=>{});
    }
    io.to(room.code).emit("combat:impact",{shooterId:shooter.id,targetId:best.id,hp:best.hp,damage,eliminated,weapon});
    emitRoom(io,room);
    checkRound(io,room,stats);
  });
  socket.on("player:respawn",()=>{
    const f=membership(socket);if(!f)return;
    Object.assign(f.player,{hp:100,alive:true,x:(Math.random()-.5)*8,z:-5-Math.random()*4});
    emitRoom(io,f.room);
  });
  socket.on("chat:send",({message}={})=>{
    const f=membership(socket);if(!f)return;
    const msg=String(message||"").replace(/[<>]/g,"").trim().slice(0,160);
    if(msg)io.to(f.room.code).emit("chat:message",{name:f.player.name,message:msg});
  });
  socket.on("voice:signal",({to,description,candidate}={})=>{
    const f=membership(socket);if(!f||!f.room.players.has(to))return;
    io.to(to).emit("voice:signal",{from:socket.id,description,candidate});
  });
  socket.on("room:leave",()=>leaveRoom(io,socket));
  socket.on("disconnect",()=>leaveRoom(io,socket));
}
function checkRound(io,room,stats){
  if(room.mode==="zombies"){
    if([...room.players.values()].filter(p=>p.bot&&p.alive).length===0){
      room.round++;io.to(room.code).emit("round:clear",{round:room.round});
      for(let i=0;i<room.round+2;i++)addBot(room,i);
      emitRoom(io,room);
    }
    return;
  }
  const alive=[...room.players.values()].filter(p=>!p.bot&&p.alive);
  const humanCount=[...room.players.values()].filter(p=>!p.bot).length;
  if(humanCount>1&&alive.length<=1&&room.phase!=="round-over"){
    room.phase="round-over";const winner=alive[0];
    if(winner)stats?.win(winner.name).catch(()=>{});
    io.to(room.code).emit("round:ended",{winner:winner?.name||"No winner"});
    clearTimeout(room.roundTimer);
    room.roundTimer=setTimeout(()=>{
      const current=rooms.get(room.code);if(!current)return;
      current.phase="active";current.round++;
      for(const p of current.players.values())if(!p.bot)Object.assign(p,{hp:100,alive:true,x:(Math.random()-.5)*8,z:-5});
      emitRoom(io,current);
    },5000);
  }
}
function addBot(room,i){
  const id=`bot-${room.round}-${i}-${crypto.randomBytes(2).toString("hex")}`;
  room.players.set(id,{id,name:`DRONE ${i+1}`,color:"#9be56d",team:2,hp:100,alive:true,score:0,kills:0,
    x:(Math.random()-.5)*12,y:0,z:-12-Math.random()*12,yaw:0,pitch:0,lastMove:0,lastShot:0,bot:true});
}
function startBots(io,room){
  for(let i=0;i<3;i++)addBot(room,i);
  room.botTimer=setInterval(()=>{
    if(!rooms.has(room.code))return;
    const humans=[...room.players.values()].filter(p=>!p.bot&&p.alive);
    const bots=[...room.players.values()].filter(p=>p.bot&&p.alive);
    if(!humans.length)return;
    for(const b of bots){
      const t=humans[Math.floor(Math.random()*humans.length)];
      b.x+=(t.x-b.x)*.025;b.z+=(t.z-b.z)*.025;b.yaw=Math.atan2(t.x-b.x,b.z-t.z);
      if(Math.random()<.018)t.hp=Math.max(0,t.hp-3);
      if(t.hp===0)t.alive=false;
    }
    emitRoom(io,room);
  },900);
}
module.exports={rooms,handleSocket,roomView,MAX};
