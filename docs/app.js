/* Front end for the Company Brain showcase.
   With the Python server running, every run, check and brain file is real.
   Opened as static files (for example on GitHub Pages) it uses a small scripted
   stand-in for the server, which returns the same response shape. */
(function(){
const $=id=>document.getElementById(id),RM=matchMedia('(prefers-reduced-motion: reduce)');
const CN=['Sales agent','Marketing agent','Coding agent','Research agent','Support agent','Finance agent'];
const THREAD=[[4,0,'Can we refund ticket 7?'],[0,5,'What is the refund limit?'],[5,4,'Which ticket do you mean?'],[4,3,'Please find the refund policy.'],[3,2,'Where is the policy stored?'],[2,0,'Who owns the policy?'],
 [0,4,'Assume a full refund for now.','An assumption enters the thread.'],[4,5,'Issue a full refund on ticket 7.','The assumption is now treated as fact.'],[5,1,'Refund issued. Please tell the customer.','Money moved on a guess.'],[1,4,'What was ticket 7 about?','The conversation has looped back to the start.']];
const STEP_REASON=['One workflow, run until you trust it','Reason: the same narrow task every day','Reason: work that can run at the same time','Reason: needs access the others should not have','Reason: more material than fits in one context'];
const JOB_WORKERS=[[0],[1,2],[3],[4,5]];
let S=null,live=false,mode='master',busy=false,auto=false,timers=[];

/* ---------- scripted stand-in for the server (static hosting only) ---------- */
const local=(function(){
  const L={team:[false,false,false,false],runs:0,accepted:0,ready:false,model:'scripted-a',last:null,late:null,hist:[],ex:[],cex:false};
  const R=[['The same narrow task comes up every day','A worker that does only that task, with its own brief','Ticket replies worker'],['Several pieces of work could run at the same time','Workers that run in parallel and report back separately','Two order check workers'],['A task needs tools or access the others should not have','A worker with only those permissions, kept apart from the rest','Credit notes worker'],['One job needs more material than fits in a single context','Workers that each read a part and return a summary','Two contract readers']];
  const B=(task,inputs,done_when,limits,returns)=>({task,inputs,done_when,limits,returns});
  const hand=(w,worker,brief,attempts)=>({w,worker,brief,attempts,ok:true});
  function status(){return JSON.parse(JSON.stringify({team:L.team,runs:L.runs,accepted:L.accepted,ready:L.ready,next:L.team.indexOf(false)<0?null:L.team.indexOf(false),
    reasons:R.map(r=>({notice:r[0],add:r[1],label:r[2]})),workers:['Ticket replies','Orders: north','Orders: south','Credit notes','Contracts A to M','Contracts N to Z'],
    model:L.model,models:[{id:'scripted-a',label:'Scripted model A'},{id:'scripted-b',label:'Scripted model B'}],last:L.last,
    brain:[{file:'business.md',title:'How the business works',text:'Sample Pantry Co makes instant coffee, breakfast cereal, cocoa drink, bottled water and pet food. It sells through distributors and supermarkets in a north and a south region. Requests arrive every day from distributors and customers.',new:[]},
     {file:'rules.md',title:'The rules',text:'Never send anything outside the company without approval. Never refund above the policy amount. Never issue a credit note for a claim that has not been approved. Sending ticket replies needs your approval first.',new:[]},
     {file:'decisions.md',title:'The history',text:'Damaged-goods claims are settled by credit note, not cash. Short orders ship in part, with the rest to follow.',new:L.hist},
     {file:'examples/',title:'What good looks like',text:'Approved work the master agent compares results with: credit-notes.md, order-checks.md, ticket-replies.md.',new:L.ex}]}))}
  function run(){L.runs++;L.ready=false;const t=L.team,g=L.model==='scripted-a'?'Hello':'Dear',n=L.late?12:11,msgs=2+(t[0]?4:0)+(t[1]?4:0)+(t[2]?2:0)+(t[3]?4:0);
    const jobs=[
     Object.assign({key:'tickets',title:'Reply to 12 unanswered support tickets',ok:true,drafts:n,sample:g+' Dana, your order can be changed until it is packed, and we have noted your request. (Policy section 5: Orders) Sample Pantry Co customer care',
       notes:[{kind:'example',text:'the three ticket replies you were happy with'+(L.accepted?', and '+L.accepted+' accepted since.':'.')}].concat(L.late?[{kind:'reuse',text:L.late+' Already in the history, so it was not asked again.'}]:[])},
       t[0]?{by:'workers',handoffs:[hand(0,'Ticket replies',B('Draft replies to today\'s 12 unanswered support tickets','The tickets, the refund policy, the tone guide','Each reply answers the question and names the policy section used','Draft only. Do not send. No refund above the policy amount','One draft per ticket, and a list of any you could not answer'),
         [{result:n+' drafts returned. None left unanswered.',ok:false,reason:'2 replies do not name the policy section used (ticket 3, 9).'},{result:n+' drafts returned. None left unanswered.',ok:true,reason:''}])]}
        :{by:'master',handoffs:[],solo:'Drafted '+n+' replies itself. Each one names the policy section it used.'+(L.late?'':' One more is waiting for your decision.')}),
     Object.assign({key:'orders',title:'Check today\'s distributor orders against stock',ok:true,notes:[{kind:'example',text:'the two order checks you approved.'},{kind:'reuse',text:'Short orders ship in part, with the rest to follow. Already in the history, so it was not raised with you.'}]},
       t[1]?{by:'workers',handoffs:['north','south'].map((r,i)=>hand(i+1,'Orders: '+r,B('Check today\'s '+r+' region orders against warehouse stock',r[0].toUpperCase()+r.slice(1)+' orders, the stock list','Every order marked "can ship" or "short", with the item that is short','Read only. Do not change orders','One list for the region'),[{result:i?'ORD-S-202 is short on Bottled water 1.5L.':'All north orders can ship.',ok:true,reason:''}]))}
        :{by:'master',handoffs:[],solo:'Checked the north orders, then the south orders, one after the other. All north orders can ship. ORD-S-202 is short on Bottled water 1.5L.'}),
     Object.assign({key:'credit',title:'Issue credit notes for approved damaged-goods claims',ok:true,notes:[{kind:'example',text:'the credit note you approved.'},{kind:'reuse',text:'Damaged-goods claims are settled by credit note, not cash. Already in the history.'}]},
       t[2]?{by:'workers',handoffs:[hand(3,'Credit notes',B('Issue credit notes for the 2 approved claims','The approved claims, the credit policy','Each credit note matches its approved claim amount','Only approved claims. Nothing above the claim amount','The credit note numbers'),[{result:'2 credit notes issued, each matching its claim.',ok:true,reason:''}])]}
        :{by:'master',handoffs:[],solo:'Prepared 2 credit notes for you to issue. The master agent has no access to the finance system.'}),
     Object.assign({key:'contracts',title:'Answer a retailer question that needs every distributor contract',ok:true,read:t[3]?12:6,total:12,notes:[L.cex?{kind:'example',text:'the contract answer you accepted.'}:{kind:'none',text:'checked against the brief only. Accept a full answer to make it the first example.'}]},
       t[3]?{by:'workers',handoffs:[['A to M','Contracts A to M: 2 have exclusivity terms.'],['N to Z','Contracts N to Z: none have exclusivity terms.']].map((x,i)=>hand(i+4,'Contracts '+x[0],B('Read distributor contracts '+x[0]+' and list any exclusivity terms','Contracts '+x[0],'Every contract listed, with its exclusivity clause or "none"','Read only. Quote the clause, do not interpret it','A summary table'),[{result:x[1],ok:true,reason:''}]))}
        :{by:'master',handoffs:[],solo:'Read 6 of the 12 contracts and said so. The full set does not fit in one context.'})];
    const k=t.filter(Boolean).length;
    const answer='Today\'s four jobs are done and checked. '+(k===0?'I did all four myself.':k===4?'All four were handed to workers, and I checked each result against its brief.':k+' handed to workers and checked against their briefs; I did the other '+(4-k)+' myself.')
      +' ORD-S-202 is short on Bottled water 1.5L, so it ships in part, as you decided before. '+(t[2]?'The credit notes are issued.':'The credit notes are ready for you to issue.')+' '
      +(t[3]?'Every contract was read: 2 have exclusivity terms (Birch and Co, Elm Street Foods).':'I could only read 6 of the 12 contracts for the retailer question; of those, 2 have exclusivity terms (Birch and Co, Elm Street Foods).');
    L.last={run:L.runs,model:L.model,jobs,answer,accepted:false,ok:true,messages:msgs,sent_back:t[0]?1:0,
      question:L.late?null:{text:'One ticket asks what happens after a late delivery. There is no decision on this yet. What should the reply offer?',options:[{id:'replacement',label:'Send a replacement'},{id:'voucher',label:'Offer a voucher'}]}};
    return status()}
  return function(path,body){
    if(path==='run')return run();
    if(path==='decide'){L.late='Late deliveries get a '+body.option+'.';L.hist.push(L.late+' Decided in run '+L.last.run+'.');L.last.question=null;L.last.jobs[0].drafts++;L.last.jobs[0].notes.push({kind:'new',text:L.late+' Recorded in the history, and the last reply drafted from it.'})}
    if(path==='accept'){L.last.accepted=true;L.accepted++;L.ready=L.team.includes(false);L.hist.push('Run '+L.last.run+' accepted. Ticket replies approved to send.');L.ex.push('accepted-run-'+L.last.run+'.md');if(L.team[3]&&!L.cex){L.cex=true;L.ex.push('contract-answers.md')}}
    if(path==='add_worker'){L.team[body.index]=true;L.ready=false}
    if(path==='model')L.model=body.model;
    if(path==='reset')Object.assign(L,{team:[false,false,false,false],runs:0,accepted:0,ready:false,model:'scripted-a',last:null,late:null,hist:[],ex:[],cex:false});
    return status()}
})();
async function api(path,body){
  if(!live)return local(path,body||{});
  const r=await fetch('api/'+path,path==='status'?undefined:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});
  const j=await r.json();if(!r.ok)throw new Error(j.error||'Request failed');return j}

/* ------------------------------- rendering ------------------------------- */
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
function say(cls,txt,small){const m=el('div','msg '+cls,txt);if(small)m.appendChild(el('small','',small));$('msgs').appendChild(m);$('msgs').scrollTop=1e6;return m}
function later(ms,fn){if(RM.matches)ms=ms/20;timers.push(setTimeout(fn,ms))}
const step=()=>S.team.filter(Boolean).length;
const workers=()=>S.team.flatMap((on,i)=>on?JOB_WORKERS[i]:[]);
const modelLabel=()=>(S.models.find(m=>m.id===S.model)||{label:S.model}).label;
const openAsk=()=>$('msgs').querySelector('.ask button'),openApprove=()=>$('msgs').querySelector('.approve:not(:disabled)');
function lock(v){busy=v;refresh()}
function refresh(){
  document.querySelectorAll('#chips button, [data-mode], [data-model], #restart').forEach(b=>b.disabled=busy);
  document.querySelectorAll('#grow button').forEach(b=>b.disabled=busy||!(S.ready&&+b.dataset.add===S.next));
  timeline()}
function brain(used){$('brain').textContent='';S.brain.forEach(b=>{const li=el('li'),row=el('div','row');row.appendChild(el('b','',b.title));
  if(used)row.appendChild(el('span','chip deny','Read for this run'));li.appendChild(row);li.appendChild(el('div','file',b.file));li.appendChild(el('p','',b.text));
  b.new.forEach(h=>li.appendChild(el('p','new','New: '+h)));$('brain').appendChild(li)});
  $('brain-sub').textContent='Files the business owns · unchanged by the model underneath (now '+modelLabel()+')'}
function timeline(){const s=step()+(S.next==null&&S.last&&S.last.accepted?1:0),names=['Master agent alone'].concat(S.reasons.map(r=>r.label));$('timeline').textContent='';
  names.forEach((t,i)=>{const li=el('li',i<s?'done':i===s?'now':'');li.appendChild(el('span','num',i<s?'\u2713':String(i+1)));const d=el('div');d.appendChild(el('b','',(i?'+ ':'')+t));d.appendChild(el('span','',STEP_REASON[i]));li.appendChild(d);if(i===s)li.setAttribute('aria-current','step');$('timeline').appendChild(li)});
  $('hint').textContent=busy?'Running the day\u2026':S.ready?'Next: add the worker the master agent asked for.':openAsk()?'Next: answer the master agent\u2019s question. It will only ask once.':openApprove()?'Next: accept the result if you trust it.':s===5?'The team is complete. Every worker reports to the master agent.':'Next: run the day with '+(s?'the team so far.':'the master agent alone.');
  $('play').textContent=auto?'Stop':'Play the whole story';$('play').disabled=!auto&&(busy||s===5)}
function grow(){$('grow').textContent='';
  $('grow-sub').textContent=S.next==null?'Every reason has been met':S.ready?'The master agent has a reason to add one':'Locked until you accept a result from the team so far';
  S.reasons.forEach((r,i)=>{const li=el('li'),row=el('div','row');row.appendChild(el('b','',r.notice));if(S.team[i])row.appendChild(el('span','chip ran','Added'));else if(i===S.next&&S.ready)row.appendChild(el('span','chip deny','Noticed'));li.appendChild(row);li.appendChild(el('p','',r.add+'.'));
    if(!S.team[i]){const b=el('button','reset','Add: '+r.label.toLowerCase());b.type='button';b.dataset.add=i;b.onclick=()=>addWorker(i);li.appendChild(b)}
    $('grow').appendChild(li)});refresh()}
function idleStats(){scene.stats('Workers '+workers().length+' · Results you accepted '+S.accepted)}
function card(title,b){const d=el('div','brief'),row=el('div','row');row.appendChild(el('h3','',title));const chip=el('span','chip wait',b?'Briefed':'Working');row.appendChild(chip);d.appendChild(row);
  if(b){const dl=el('dl');[['Task',b.task],['Inputs',b.inputs],['Done when',b.done_when],['Limits',b.limits],['Return',b.returns]].forEach(([k,v])=>{dl.appendChild(el('dt','',k));dl.appendChild(el('dd','',v))});d.appendChild(dl)}
  const res=el('div','res');res.hidden=true;d.appendChild(res);$('cards').appendChild(d);
  return {add(label,txt,cls){const x=el('div','res '+(cls||''));x.appendChild(el('b','',label+' '));x.appendChild(document.createTextNode(txt));d.appendChild(x);return x},
    set(cls,label,cc){chip.className='chip '+cls;chip.textContent=label;d.className='brief '+(cc||'')},show(label,txt){res.hidden=false;res.textContent='';res.appendChild(el('b','',label+' '));res.appendChild(document.createTextNode(txt))}}}
function notes(c,job){job.notes.forEach(n=>{
  if(n.kind==='example')c.add('Compared with examples:',n.text);
  else if(n.kind==='none')c.add('No example yet:',n.text);
  else if(n.kind==='reuse'){c.add('Decision reused:',n.text,'reuse');scene.brain()}
  else c.add('New decision:',n.text,'reuse')});
  if(job.sample)c.add('One of the drafts:',job.sample,'sample')}

/* ------------------------------- one run ------------------------------- */
async function run(){
  if(busy)return;lock(true);say('user','Handle today\u2019s requests');$('cards').textContent='';scene.active([]);scene.send('you','master','goal');
  const th=say('agent think','Reading the company brain\u2026');
  try{S=await api('run')}catch(e){th.remove();say('agent warn',e.message);auto=false;lock(false);return}
  const last=S.last;let msgs=1,done=0,self=0,back=0;
  const stat=()=>scene.stats('Messages '+msgs+' · Jobs finished '+done+' of 4 · Done by the master itself '+self+' · Sent back '+back);stat();
  later(900,()=>{scene.brain();brain(true);th.textContent='Working through today\u2019s four jobs\u2026'});
  let t=1700;
  last.jobs.forEach(job=>{
    if(job.by==='master'){let c;later(t,()=>{c=card(job.title);c.show('Master agent:','doing this itself.')});t+=1300;
      later(t,()=>{scene.brain();self++;if(job.ok)done++;c.set(job.ok?'ran':'bad',job.ok?'Checked':'Not finished',job.ok?'good':'bad');c.show('Done by the master agent itself.',job.solo);notes(c,job);stat()});t+=500;return}
    const cs=[];later(t,()=>{scene.active(job.handoffs.map(h=>h.w));job.handoffs.forEach(h=>{cs.push(card(h.worker+' worker',h.brief));scene.send('master',h.w,'brief');msgs++});stat()});t+=1700;
    job.handoffs.forEach((h,k)=>{h.attempts.forEach((a,n)=>{
        later(t,()=>{scene.send(h.w,'master','result');msgs++;cs[k].set('wait','Returned');cs[k].show('Result:',a.result);stat()});t+=1100;
        if(!a.ok){const final=n===h.attempts.length-1;later(t,()=>{if(!final){scene.send('master',h.w,'reject');msgs++;back++}cs[k].set('bad',final?'Not finished':'Sent back','bad');cs[k].show(final?'Check failed, and the retries are used up.':'Check failed. Sent back:',a.reason);stat()});t+=1600}});
      later(t,()=>{if(h.ok)cs[k].set('ran','Checked','good');if(k===0)notes(cs[k],job)});t+=300});
    later(t,()=>{if(job.ok)done++;stat()});t+=300});
  later(t+500,()=>{scene.active([]);scene.send('master','you','answer');msgs++;stat();th.remove();
    const m=say(last.ok?'agent ok':'agent warn',last.answer,last.ok?'The rules say replies need your approval before they are sent.':'A job did not pass its check, so there is nothing to accept. Run the day again.');
    if(last.ok)answerControls(m,last);
    lock(false);if(auto&&last.ok)later(1500,()=>{const o=openAsk();o?o.click():openApprove()&&openApprove().click()});if(!last.ok)auto=false;timeline()})}
function answerControls(m,last){
  const b=el('button','approve','Accept the result and approve sending');b.type='button';
  if(last.question){b.disabled=true;const qd=el('div','ask');qd.appendChild(el('p','',last.question.text));
    last.question.options.forEach(o=>{const ob=el('button','reset',o.label);ob.type='button';ob.onclick=async()=>{try{S=await api('decide',{option:o.id})}catch(e){say('agent warn',e.message);return}
      qd.textContent='';qd.appendChild(el('p','new','Decided: '+o.label.toLowerCase()+'. Recorded in the history.'));b.disabled=false;brain(true);scene.brain();timeline();if(auto)later(1200,()=>b.click())};qd.appendChild(ob)});m.appendChild(qd)}
  b.onclick=async()=>{b.disabled=true;try{S=await api('accept')}catch(e){say('agent warn',e.message);return}
    b.textContent='Accepted and recorded';brain(true);scene.brain();
    if(S.next!=null){const r=S.reasons[S.next];say('agent','Recorded. One thing I noticed today: '+r.notice.toLowerCase()+'. That is a reason to add '+r.add.charAt(0).toLowerCase()+r.add.slice(1)+'.');if(auto){const i=S.next;later(1800,()=>addWorker(i))}}
    else{say('agent','Recorded. The team is as wide as today\u2019s work needs, and I am still the one place where the whole job is understood.');auto=false}
    grow();idleStats()};
  m.appendChild(b)}
async function addWorker(i){if(busy||!S.ready||i!==S.next)return;try{S=await api('add_worker',{index:i})}catch(e){say('agent warn',e.message);return}
  scene.show(workers(),S.team[2]?[3]:[]);grow();idleStats();const r=S.reasons[i];
  say('agent','Added: '+r.label.toLowerCase()+'. '+r.add+'. '+(JOB_WORKERS[i].length>1?'They report':'It reports')+' to me, not to the other workers.');
  if(auto)later(1600,async()=>{if(step()===3&&S.models.length>1){await setModel(S.models.find(m=>m.id!==S.model).id);later(2200,run)}else run()})}
async function setModel(id){if(busy||id===S.model)return;try{S=await api('model',{model:id})}catch(e){say('agent warn',e.message);return}
  models();scene.model(modelLabel(),S.models.findIndex(m=>m.id===id)%2===1,true);brain(S.runs>0);
  const h=S.brain[2].new.length,x=S.brain[3].new.length;
  if(mode==='master')say('agent','The model underneath me is now '+modelLabel()+'. The company brain did not change: the same four files, with '+h+' new history '+(h===1?'entry':'entries')+' and '+x+' new '+(x===1?'example':'examples')+' since you started. Nothing the business learned was lost.')}
function models(){$('models').textContent='';S.models.forEach(m=>{const b=el('button','',m.label);b.type='button';b.dataset.model=m.id;b.setAttribute('aria-pressed',m.id===S.model);b.onclick=()=>setModel(m.id);$('models').appendChild(b)})}

/* --------------------- group chat: an illustration --------------------- */
function runChat(){if(busy)return;lock(true);say('user','Handle today\u2019s requests');let msgs=0;const stat=()=>scene.stats('Messages '+msgs+' · Jobs finished 0 of 4 · Owner of the result: none');
  $('thread').textContent='';stat();const th=say('agent think','The agents are discussing it\u2026');let t=600;
  THREAD.forEach(m=>{later(t,()=>{scene.send(m[0],m[1],'chat');msgs++;stat();const li=el('li');li.appendChild(el('b','',CN[m[0]]+' to '+CN[m[1]].toLowerCase()+': '));li.appendChild(document.createTextNode(m[2]));if(m[3])li.appendChild(el('span','flag',m[3]));$('thread').appendChild(li)});t+=800});
  later(t+400,()=>{th.remove();say('agent warn','Marketing agent: the customer on ticket 7 has been told a full refund is coming.','Nobody checked this. The full refund was a guess that two other agents built on, and the other eleven tickets are still unanswered.');lock(false)})}

function setMode(m){mode=m;timers.forEach(clearTimeout);timers=[];busy=false;auto=false;document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===m));
  const one=m==='master';$('story').hidden=!one;scene.names(one?S.workers:CN);scene.mode(m);scene.show(one?workers():[0,1,2,3,4,5],one&&S.team[2]?[3]:[]);
  scene.model(modelLabel(),S.models.findIndex(x=>x.id===S.model)%2===1,false);
  $('cards').hidden=!one;$('thread').hidden=one;$('growcard').hidden=!one;$('cards').textContent='';$('thread').textContent='';
  $('chat-title').textContent=one?'Master agent':'Agent group chat';$('work-title').textContent=one?'Today\u2019s run':'Message thread';
  $('work-sub').textContent=one?'What the master did itself, and what it handed off and checked':'Every agent can message every other agent';
  $('banner').textContent='';$('banner').appendChild(el('b','',one?(live?'Live. ':'Scripted demo. '):'Group chat. '));
  $('banner').appendChild(document.createTextNode(one?(live?'One master agent, built around one workflow: the day\u2019s distributor and customer requests. The runs, the checks and the brain files are real.':'No backend is connected, so this page follows a script. Run the Python server for the real master agent, checks and brain files.'):'Six capable agents pass messages to one another, and nobody owns the result. An illustration of the idea, not measured data.'));
  $('chips').textContent='';const b=el('button','','Handle today\u2019s requests');b.type='button';b.onclick=()=>one?run():runChat();$('chips').appendChild(b);
  $('msgs').textContent='';say('agent',one?'Hello. I\u2019m the master agent for Sample Pantry Co. I handle one workflow: the day\u2019s distributor and customer requests. I answer to you for the result.':'Six agents are connected to one another. Give them today\u2019s requests and watch the thread.');
  if(one){idleStats();if(S.last&&!S.last.accepted&&S.last.ok){const mm=say('agent ok',S.last.answer,'From the last run. The rules say replies need your approval before they are sent.');answerControls(mm,S.last)}}
  else scene.stats('Messages 0 · Jobs finished 0 of 4');
  brain();models();grow();
  (one?$('cards'):$('thread')).appendChild(el(one?'p':'li','note',one?'No run on screen yet. Start today\u2019s run to see each job.':'No messages yet.'))}
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>setMode(b.dataset.mode));
$('restart').onclick=async()=>{if(busy)return;auto=false;S=await api('reset');setMode('master')};
$('play').onclick=()=>{if(auto){auto=false;timeline();return}auto=true;timeline();if(busy)return;const o=openAsk(),a=openApprove();if(o)o.click();else if(a)a.click();else if(S.ready&&S.next!=null)addWorker(S.next);else run()};
fetch('api/status').then(r=>r.ok?r.json():Promise.reject()).then(s=>{live=true;S=s}).catch(()=>{S=local('status')}).then(()=>setMode('master'));
})();
