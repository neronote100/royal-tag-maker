'use strict';
const $=id=>document.getElementById(id);
let data;
function list(id,names,ranked=false,records={}){
 const box=$(id);box.replaceChildren();
 if(names===null||names===undefined){box.textContent='比較データなし・未確認';return;}
 const q=$('query').value.normalize('NFKC').toLowerCase().trim();
 let shown=0;
 names.forEach((n,i)=>{
  if(q&&!n.normalize('NFKC').toLowerCase().includes(q))return;
  const row=document.createElement('div'),a=document.createElement('a');
  row.className='row';a.className='tag';a.textContent=(ranked?(i+1)+'位　':'')+'#'+n;
  a.href='https://note.com/hashtag/'+encodeURIComponent(n);a.target='_blank';a.rel='noopener';
  row.append(a);if(records[n]){const p=document.createElement('p');p.className='muted';p.textContent=records[n].label;row.append(p);}box.append(row);shown++;
 });
 if(!shown)box.textContent=names.length?'検索条件に一致なし':'なし';
}
function renderRecords(){
 const box=$('allRecords');box.replaceChildren();
 const q=$('query').value.normalize('NFKC').toLowerCase().trim();
 const records=Object.entries(data.trend_records||{}).filter(([n])=>n.normalize('NFKC').toLowerCase().includes(q));
 const sort=$('recordSort').value;
 records.sort((a,b)=>sort==='rank'?a[1].best_rank-b[1].best_rank||b[1].appearances-a[1].appearances:b[1][sort]-a[1][sort]||a[1].best_rank-b[1].best_rank||a[0].localeCompare(b[0],'ja'));
 $('recordScope').textContent='記録開始 '+(data.tracking_since?.slice(0,10)||'未観測')+' ／ '+records.length+'種類（最新集計・選択日には連動しません）';
 for(const [n,r] of records){
  const row=document.createElement('div'),a=document.createElement('a'),p=document.createElement('p');
  row.className='row';a.className='tag';a.textContent='#'+n;a.href='https://note.com/tag/'+encodeURIComponent(n);a.target='_blank';a.rel='noopener';
  p.className='muted';p.textContent='通算'+r.appearances+'度登場 ｜ 最長'+r.best_streak+'回連続 ｜ 最高'+r.best_rank+'位 ｜ 掲載観測'+r.observations+'回 ｜ 最終 '+r.last_seen.slice(0,16).replace('T',' ');
  row.append(a,p);box.append(row);
 }
 if(!records.length)box.textContent='該当記録なし';
}
function render(reset=false){
 const d=data.days.find(x=>x.day===$('day').value);if(!d)return;
 $('status').textContent=d.day+' の観測結果';
 $('newCount').textContent=d.new.length.toLocaleString();
 $('addedCount').textContent=d.topic?d.topic.added.length.toLocaleString():'—';
 $('removedCount').textContent=d.topic?d.topic.removed.length.toLocaleString():'—';
 $('scope').textContent=d.topic?'比較日 '+d.topic.previous_day+' ／ 共通 '+d.topic.common_pages+'カテゴリ'+(d.topic.excluded_pages.length?' ／ 片方のみ観測（比較除外）：'+d.topic.excluded_pages.join('、'):''):'比較可能なカテゴリ観測データなし。';
 list('newRows',d.new);list('addedRows',d.topic?.added);list('removedRows',d.topic?.removed);
 const sel=$('trendSample');
 if(reset||!sel.options.length||sel.dataset.day!==d.day){
  sel.replaceChildren();sel.dataset.day=d.day;
  for(const sample of d.trend_samples||[]){const o=document.createElement('option');o.value=sample.observed_at;o.textContent=sample.observed_at.slice(11,16)+' JST';sel.append(o);}
  if(!sel.options.length){const o=document.createElement('option');o.value='';o.textContent='日別記録のみ';sel.append(o);}
 }
 const sample=(d.trend_samples||[]).find(s=>s.observed_at===sel.value);
 if(sample){
  const all=data.days.flatMap(x=>x.trend_samples||[]).sort((a,b)=>a.observed_at.localeCompare(b.observed_at));
  const prev=all.filter(x=>x.observed_at<sample.observed_at).at(-1);
  $('trendTime').textContent='観測 '+sample.observed_at.replace('T',' ')+' ／ '+sample.ranks.length+'件';
  list('rankRows',sample.ranks,true,sample.records||{});list('trendAdded',prev?sample.ranks.filter(n=>!prev.ranks.includes(n)):null);list('trendRemoved',prev?prev.ranks.filter(n=>!sample.ranks.includes(n)):null);
 }else{
 $('trendTime').textContent=d.trend_observed_at?'観測 '+d.trend_observed_at.replace('T',' '):'観測時刻未記録'+(d.trend_ranks&&d.trend_ranks.length<19?'（取得不完全）':'');
 list('rankRows',d.trend_ranks,true);list('trendAdded',d.trend?.added);list('trendRemoved',d.trend?.removed);
 }
 renderRecords();
 list('contestAdded',d.contest?.added);list('contestRemoved',d.contest?.removed);
}
$('day').addEventListener('change',()=>render(true));$('query').addEventListener('input',()=>render());$('trendSample').addEventListener('change',()=>render());$('recordSort').addEventListener('change',()=>{if(data)renderRecords();});
(async()=>{try{
 const r=await fetch('changes.json',{cache:'no-cache'});if(!r.ok)throw Error('HTTP '+r.status);
 data=await r.json();if(!Array.isArray(data.days)||!data.days.length)throw Error('日付データなし');
 for(const d of data.days){const o=document.createElement('option');o.value=d.day;o.textContent=d.day;$('day').append(o);}
 render();
}catch(e){$('status').textContent='読み込みエラー：'+e.message;}})();
