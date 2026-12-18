/* 3D view of the company, drawn on a 2D canvas with a hand-written perspective
   projection. No library. Every particle is one real message to or from the master agent. */
(function(){
const c=document.getElementById('scene'),x=c.getContext('2d'),out=document.getElementById('sc-count');
const RM=matchMedia('(prefers-reduced-motion: reduce)');
let W=0,H=0,D=1,yaw=-0.42,pitch=0.26,userYaw=0,drag=null,time=0,raf=0,lastT=0,mode='master',brainPulse=0;
const CY='#2FD9FF',PK='#FF4FD8',VI='#9D7BFF',INK='#EAF6FF',SOFT='#A9B8CC';
let NAMES=['Sales','Marketing','Finance','HR','Production','Supply chain'];
const N={you:{p:[-400,0,0],r:20,t:'You',s:'Set the goal'},master:{p:[-70,0,0],r:34}};
NAMES.forEach((n,i)=>{const a=i/6*Math.PI*2+1.05;N[i]={p:[250,Math.cos(a)*185,Math.sin(a)*185],r:20,t:n,hot:0,on:false,vis:true,iso:false}});
let parts=[],stats='',MODEL='',ALT=false,swap=0;
function size(){D=Math.min(window.devicePixelRatio||1,2);W=c.clientWidth;H=c.clientHeight;c.width=W*D;c.height=H*D}
function proj(p){const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
  const X=p[0]*cy+p[2]*sy,z=-p[0]*sy+p[2]*cy,Y=p[1]*cp-z*sp,Z=p[1]*sp+z*cp;
  const k=Math.min(W/1000,H/520),f=1100/(1100+Z)*k;return [W/2+(X+40)*f,H/2-Y*f-4,f]}
const bez=(a,m,b,t)=>a.map((v,i)=>(1-t)*(1-t)*v+2*(1-t)*t*m[i]+t*t*b[i]);
const COL={goal:CY,brief:CY,result:INK,answer:VI,reject:PK,chat:PK};
function send(from,to,kind){const a=N[from].p,b=N[to].p,m=[(a[0]+b[0])/2,(a[1]+b[1])/2+(kind==='chat'?60:30),(a[2]+b[2])/2];
  if(RM.matches){if(N[to].hot!=null)N[to].hot=0;draw();return}
  for(let i=0;i<3;i++)parts.push({a,m,b,t:-0.08*i,to,col:COL[kind],lead:i===0})}
function step(dt){swap=Math.max(0,swap-dt*0.8);brainPulse=Math.max(0,brainPulse-dt*0.9);for(let i=0;i<6;i++)N[i].hot=Math.max(0,N[i].hot-dt*1.5);
  N.master.hot=Math.max(0,(N.master.hot||0)-dt*1.5);for(let i=0;i<6;i++)N[i].born=Math.max(0,(N[i].born||0)-dt*0.7);
  parts=parts.filter(p=>{p.t+=dt*0.75;if(p.t<1)return true;if(p.lead)N[p.to].hot=1;return false})}
function line(a,b,col,al,dash){const p=proj(a),q=proj(b);x.globalAlpha=al;x.strokeStyle=col;x.lineWidth=1.2;x.setLineDash(dash||[]);x.beginPath();x.moveTo(p[0],p[1]);x.lineTo(q[0],q[1]);x.stroke();x.setLineDash([]);x.globalAlpha=1}
function ring(ct,r,col,al,lw,plane,dash){x.beginPath();for(let i=0;i<=56;i++){const a=i/56*Math.PI*2,cs=Math.cos(a)*r,sn=Math.sin(a)*r;
  const p=proj(plane===1?[ct[0]+cs,ct[1],ct[2]+sn]:plane===2?[ct[0]+cs,ct[1]+sn,ct[2]]:[ct[0],ct[1]+cs,ct[2]+sn]);i?x.lineTo(p[0],p[1]):x.moveTo(p[0],p[1])}
  x.globalAlpha=Math.min(1,al);x.strokeStyle=col;x.lineWidth=lw;x.setLineDash(dash||[]);x.shadowColor=col;x.shadowBlur=al>0.6?16:0;x.stroke();x.setLineDash([]);x.shadowBlur=0;x.globalAlpha=1}
function node(n,col,glow,fill){const p=proj(n.p),R=n.r*p[2];x.shadowColor=col;x.shadowBlur=glow;x.fillStyle=fill||'#0C0C18';x.strokeStyle=col;x.lineWidth=2;
  x.beginPath();x.arc(p[0],p[1],R,0,7);x.fill();x.stroke();x.shadowBlur=0;return [p[0],p[1],R]}
function label(q,t,s,col){x.textAlign='center';x.fillStyle=col||INK;x.font='600 14px Figtree, system-ui, sans-serif';x.fillText(t,q[0],q[1]+q[2]+20);
  if(s){x.fillStyle=SOFT;x.font='500 12.5px Figtree, system-ui, sans-serif';x.fillText(s,q[0],q[1]+q[2]+37)}}
function draw(){
  x.setTransform(D,0,0,D,0,0);x.clearRect(0,0,W,H);
  for(let i=-5;i<=5;i++){line([i*100-60,-270,-500],[i*100-60,-270,500],CY,0.1);line([-560,-270,i*100],[440,-270,i*100],CY,0.1)}
  const one=mode==='master';
  if(one){line(N.you.p,N.master.p,'#6B7A99',0.6);for(let i=0;i<6;i++)if(N[i].vis)line(N.master.p,N[i].p,N[i].on?CY:'#6B7A99',N[i].on?0.6:0.3)}
  else{for(let i=0;i<6;i++)for(let j=i+1;j<6;j++)line(N[i].p,N[j].p,PK,0.18);line(N.you.p,N.master.p,'#6B7A99',0.25,[4,6])}
  if(one){ring(N.master.p,58,VI,0.7+brainPulse*0.3,2+brainPulse*3,0);ring(N.master.p,58,VI,0.45+brainPulse*0.3,1.4,1);ring(N.master.p,58,VI,0.3+brainPulse*0.3,1.2,2)}
  else ring(N.master.p,58,'#6B7A99',0.35,1.2,0,[5,6]);
  const y=node(N.you,INK,10);
  const m=node(N.master,one?VI:'#6B7A99',one?22+(N.master.hot||0)*20:0,one?(ALT?'#0B2A33':'#171233'):null);if(one&&swap>0){const q=proj(N.master.p);x.globalAlpha=swap;x.fillStyle='#EAF6FF';x.beginPath();x.arc(q[0],q[1],34*q[2]*(1-swap*0.5),0,7);x.fill();x.globalAlpha=1}
  const w=[];for(let i=0;i<6;i++){const n=N[i],act=one?n.on:true;if(!n.vis){w.push(null);continue}if(n.born>0){ring(n.p,24+(1-n.born)*70,CY,n.born,2.5,0);ring(n.p,24+(1-n.born)*70,CY,n.born*0.7,1.5,1);line(N.master.p,n.p,CY,n.born)}if(one&&n.iso){ring(n.p,40,VI,0.8,1.8,0);ring(n.p,40,VI,0.5,1.2,1)}w.push(node(n,act?(one?CY:PK):'#6B7A99',act?10+n.hot*26:0,n.hot>0.5?(one?'#0E4A5C':'#5C1A4E'):null))}
  parts.forEach(p=>{if(p.t<0)return;const q=proj(bez(p.a,p.m,p.b,p.t));x.fillStyle=p.col;x.shadowColor=p.col;x.shadowBlur=12;x.beginPath();x.arc(q[0],q[1],(p.lead?5:3.4)*q[2],0,7);x.fill();x.shadowBlur=0});
  label(y,'You','Set the goal');
  x.textAlign='center';x.fillStyle=one?'#B49BFF':SOFT;x.font='600 14px Figtree, system-ui, sans-serif';
  x.fillText(one?'Master agent':'No one in charge',m[0],m[1]-m[2]*1.9-24);x.fillStyle=SOFT;x.font='500 12.5px Figtree, system-ui, sans-serif';
  x.fillText(one?MODEL+' · holds the company brain':'Every agent messages every other',m[0],m[1]-m[2]*1.9-8);
  for(let i=0;i<6;i++)if(w[i])label(w[i],NAMES[i],(one&&N[i].iso)?'Own permissions':null,(one&&!N[i].on)?SOFT:INK)}
function frame(ts){const dt=Math.min((ts-lastT)/1000||0,0.05);lastT=ts;time+=dt;if(!drag)yaw=-0.42+userYaw+Math.sin(time*0.22)*0.2;step(dt);draw();raf=requestAnimationFrame(frame)}
function start(){cancelAnimationFrame(raf);size();if(RM.matches){parts=[];yaw=-0.42+userYaw;draw()}else{lastT=performance.now();raf=requestAnimationFrame(frame)}}
c.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:userYaw};c.setPointerCapture(e.pointerId);c.style.cursor='grabbing'});
c.addEventListener('pointermove',e=>{if(!drag)return;userYaw=drag.y+(e.clientX-drag.x)*0.006;yaw=-0.42+userYaw+Math.sin(time*0.22)*0.2;if(RM.matches)draw()});
const up=()=>{drag=null;c.style.cursor='grab'};c.addEventListener('pointerup',up);c.addEventListener('pointercancel',up);
window.addEventListener('resize',()=>{size();if(RM.matches)draw()});RM.addEventListener('change',start);
window.scene={send,mode(m){mode=m;parts=[];for(let i=0;i<6;i++){N[i].on=false;N[i].hot=0}if(RM.matches)draw()},
  active(list){for(let i=0;i<6;i++)N[i].on=list.includes(i);if(RM.matches)draw()},brain(){brainPulse=1;if(RM.matches)draw()},
  stats(s){out.textContent=s},names(l){NAMES=l},model(label,alt,flash){MODEL=label;ALT=alt;swap=flash&&!RM.matches?1:0;if(RM.matches)draw()},show(list,iso){for(let i=0;i<6;i++){if(list.includes(i)&&!N[i].vis&&mode==='master'){N[i].born=1;N[i].hot=1}N[i].vis=list.includes(i);N[i].iso=(iso||[]).includes(i)}if(RM.matches)draw()}};
if(document.fonts)document.fonts.ready.then(()=>{if(RM.matches)draw()});
start();
})();
