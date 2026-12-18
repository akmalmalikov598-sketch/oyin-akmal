"use strict";
const bcrypt=require("bcryptjs");
const jwt=require("jsonwebtoken");
const crypto=require("crypto");

const memory=new Map();
let nextId=1;
const secret=()=>process.env.JWT_SECRET||"development-secret-change-me-before-deploy";
const safeName=v=>String(v||"").trim().replace(/[^A-Za-z0-9_]/g,"").slice(0,18);

async function register(username,password,db){
  username=safeName(username);
  if(!/^[A-Za-z0-9_]{3,18}$/.test(username))throw new Error("Login 3–18 belgi bo‘lsin (lotin harflari, raqam, _).");
  if(typeof password!=="string"||password.length<8||password.length>72)throw new Error("Parol 8–72 belgidan iborat bo‘lsin.");
  const hash=await bcrypt.hash(password,12);
  let user;
  if(db){
    const q=await db.query("INSERT INTO users(username,password_hash) VALUES($1,$2) RETURNING id,username,score,kills,wins,skin",[username,hash]);
    user=q.rows[0];
  }else{
    if([...memory.values()].some(u=>u.username.toLowerCase()===username.toLowerCase()))throw new Error("Bu login band.");
    user={id:nextId++,username,password_hash:hash,score:0,kills:0,wins:0,skin:"cyan"};
    memory.set(user.id,user);
  }
  return issue(user);
}
async function login(username,password,db){
  username=safeName(username);
  let user;
  if(db){const q=await db.query("SELECT * FROM users WHERE LOWER(username)=LOWER($1)",[username]);user=q.rows[0];}
  else user=[...memory.values()].find(u=>u.username.toLowerCase()===username.toLowerCase());
  if(!user||!(await bcrypt.compare(String(password||""),user.password_hash)))throw new Error("Login yoki parol noto‘g‘ri.");
  return issue(user);
}
function issue(user){
  return {token:jwt.sign({sub:String(user.id),name:user.username},secret(),{expiresIn:"14d"}),user:{
    id:user.id,username:user.username,score:Number(user.score||0),kills:Number(user.kills||0),wins:Number(user.wins||0),skin:user.skin||"cyan"
  }};
}
function verify(token){return jwt.verify(token,secret());}
function authMiddleware(req,res,next){
  try{const token=(req.headers.authorization||"").replace(/^Bearer\s+/i,"");req.auth=verify(token);next();}
  catch{res.status(401).json({error:"Kirish talab qilinadi."});}
}
module.exports={register,login,verify,authMiddleware};
