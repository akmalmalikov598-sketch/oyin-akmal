"use strict";
const express=require("express");
const http=require("http");
const helmet=require("helmet");
const {Server}=require("socket.io");
const {Pool}=require("pg");
const {register,login,authMiddleware}=require("./auth");
const {handleSocket,rooms,MAX}=require("./game");

const app=express(),server=http.createServer(app);
const io=new Server(server,{cors:{origin:true},pingInterval:25000,pingTimeout:20000,maxHttpBufferSize:1e5});
const db=process.env.DATABASE_URL?new Pool({
  connectionString:process.env.DATABASE_URL,
  ssl:process.env.NODE_ENV==="production"?{rejectUnauthorized:false}:false
}):null;
app.use(helmet({contentSecurityPolicy:false,crossOriginEmbedderPolicy:false}));
app.use(express.json({limit:"32kb"}));
app.use(express.static("public"));
async function initDb(){
  if(!db)return;
  await db.query(`
    CREATE TABLE IF NOT EXISTS users(
      id BIGSERIAL PRIMARY KEY,username VARCHAR(18) UNIQUE NOT NULL,password_hash TEXT NOT NULL,
      score BIGINT DEFAULT 0,kills BIGINT DEFAULT 0,wins BIGINT DEFAULT 0,
      skin VARCHAR(24) DEFAULT 'cyan',created_at TIMESTAMPTZ DEFAULT NOW()
    );
  `);
}
const stats={
  async add(username,{score=0,kills=0}){if(db)await db.query("UPDATE users SET score=score+$1,kills=kills+$2 WHERE username=$3",[score,kills,username]);},
  async win(username){if(db)await db.query("UPDATE users SET wins=wins+1 WHERE username=$1",[username]);}
};
app.get("/health",(_req,res)=>res.json({ok:true,rooms:rooms.size,database:!!db,maxPlayers:MAX}));
app.post("/api/register",async(req,res)=>{try{res.json(await register(req.body.username,req.body.password,db));}catch(e){res.status(400).json({error:e.message||"Ro‘yxatdan o‘tib bo‘lmadi."});}});
app.post("/api/login",async(req,res)=>{try{res.json(await login(req.body.username,req.body.password,db));}catch(e){res.status(401).json({error:e.message||"Kirish amalga oshmadi."});}});
app.get("/api/me",authMiddleware,async(req,res)=>{
  try{
    if(!db)return res.json({user:{id:req.auth.sub,username:req.auth.name}});
    const q=await db.query("SELECT id,username,score,kills,wins,skin FROM users WHERE id=$1",[req.auth.sub]);
    q.rows[0]?res.json({user:q.rows[0]}):res.status(404).json({error:"Akkaunt topilmadi."});
  }catch{res.status(500).json({error:"Profilni olishda xatolik."});}
});
app.get("/api/leaderboard",async(_req,res)=>{
  try{if(!db)return res.json({items:[]});const q=await db.query("SELECT username,score,kills,wins FROM users ORDER BY score DESC LIMIT 50");res.json({items:q.rows});}
  catch{res.status(500).json({error:"Reyting yuklanmadi."});}
});
io.use((socket,next)=>{
  const token=socket.handshake.auth?.token;
  if(!token){socket.user=null;return next();}
  try{socket.user=require("./auth").verify(token);next();}catch{next(new Error("Sessiya muddati tugagan."));}
});
io.on("connection",socket=>handleSocket(io,socket,stats));
const port=Number(process.env.PORT||3000);
initDb().then(()=>server.listen(port,()=>console.log(`UZ ARENA Ultimate listening on ${port}`)))
  .catch(e=>{console.error("Startup error:",e);process.exit(1);});
