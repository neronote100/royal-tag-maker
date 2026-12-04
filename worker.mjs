// Cloudflare fallback scheduler. HTTP requests only serve existing static assets.
const API='https://api.github.com/repos/neronote100/royal-tag-maker';
const MIN=60000, HOUR=60*MIN;
const workflows={daily:'daily-tags.yml',trend:'trend.yml'};
export function slots(now){
 const shifted=new Date(now+9*HOUR);
 const midnight=Date.UTC(shifted.getUTCFullYear(),shifted.getUTCMonth(),shifted.getUTCDate())-9*HOUR;
 const daily=midnight+(5*60+17)*MIN;
 const trend=midnight+(Math.floor((now-midnight)/ (3*HOUR))*180+27)*MIN;
 return {daily: now>=daily+20*MIN?daily:null, trend:now>=trend+20*MIN?trend:trend-3*HOUR};
}
export function decision(now,runs){
 const due=slots(now);
 // Both workflows share the same GitHub concurrency group. Never enqueue while either is active.
 if(Object.values(runs).flat().some(r=>r.status!=='completed'))return {action:null,reason:'active'};
 for(const name of ['daily','trend']){
  const slot=due[name];if(slot===null)continue;
  const current=runs[name].filter(r=>Date.parse(r.created_at)>=slot);
  if(current.some(r=>r.status==='completed'&&r.conclusion==='success'))continue;
  if(current.some(r=>now-Date.parse(r.created_at)<30*MIN))continue;
  if(current.length>=3)continue; // bound automatic attempts per slot
  return {action:name,slot,reason:'missing_success'};
 }
 return {action:null,reason:'healthy_or_retry_limit'};
}
async function github(env,path,options={}){
 const res=await fetch(API+path,{...options,headers:{
  'Accept':'application/vnd.github+json','Authorization':'Bearer '+env.GITHUB_DISPATCH_TOKEN,
  'X-GitHub-Api-Version':'2022-11-28','User-Agent':'RoyalTagWatchdog/1.0',
  ...(options.headers||{})
 }});
 if(!res.ok)throw Error('GitHub API HTTP '+res.status+' '+path.split('?')[0]);
 return res;
}
async function alert(env,message){
 if(!env.WATCHDOG_DISCORD_WEBHOOK)return;
 const u=new URL(env.WATCHDOG_DISCORD_WEBHOOK);
 if(u.protocol!=='https:'||u.hostname!=='discord.com'||!u.pathname.startsWith('/api/webhooks/'))throw Error('Invalid watchdog webhook');
 let r;
 try{r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:message,allowed_mentions:{parse:[]}}),redirect:'error'});}
 catch{throw Error('Watchdog Discord connection failed (redacted)');}
 if(!r.ok)throw Error('Watchdog Discord HTTP '+r.status);
}
export async function check(env,now=Date.now()){
 if(!env.GITHUB_DISPATCH_TOKEN){console.warn('Royal watchdog inactive: GITHUB_DISPATCH_TOKEN not configured');return;}
 const entries=await Promise.all(Object.entries(workflows).map(async ([name,file])=>{
  const r=await github(env,'/actions/workflows/'+file+'/runs?per_page=20');
  const body=await r.json();if(!Array.isArray(body.workflow_runs))throw Error('Invalid workflow runs');
  return [name,body.workflow_runs];
 }));
 const runs=Object.fromEntries(entries);
 const result=decision(now,runs);
 if(result.action){
  await github(env,'/actions/workflows/'+workflows[result.action]+'/dispatches',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:'main'})});
  console.log('Recovery dispatched',result.action,new Date(result.slot).toISOString());
 }else console.log('Watchdog',result.reason);
 // Bounded alert window, once per three-hour cron cycle under ordinary delivery.
 const jst=new Date(now+9*HOUR);
 if(jst.getUTCHours()%3===1&&jst.getUTCMinutes()>=37&&jst.getUTCMinutes()<52){
  const due=slots(now);
  const stale=Object.keys(workflows).filter(n=>due[n]!==null&&now-due[n]>=60*MIN&&!runs[n].some(r=>Date.parse(r.created_at)>=due[n]&&r.conclusion==='success'));
  if(stale.length)await alert(env,'⚠️ ROYAL TAG MAKER｜定期処理の正常終了を確認できません: '+stale.join(' / ')+'\nhttps://github.com/neronote100/royal-tag-maker/actions');
 }
}
export default {
 fetch(request,env){return env.ASSETS.fetch(request);},
 async scheduled(controller,env,ctx){
  try{await check(env,Date.now());}catch(e){
   // Do not log exception objects from requests carrying credentials.
   console.error('Royal watchdog check failed:',e instanceof Error&&/^GitHub API HTTP \d+ /.test(e.message)?e.message:'network or configuration error');
   throw new Error('Royal watchdog check failed');
  }
 }
};
