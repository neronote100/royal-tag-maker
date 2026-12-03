'use strict';
const $=id=>document.getElementById(id);
let data;
function list(id,names,ranked=false){
 const box=$(id);box.replaceChildren();
 if(names===null||names===undefined){box.textContent='比較データなし・未確認';return;}
 const q=$('query').value.normalize('NFKC').toLowerCase().trim();
 let shown=0;
 names.forEach((n,i)=>{
  if(q&&!n.normalize('NFKC').toLowerCase().includes(q))return;
  const row=document.createElement('div'),a=document.createElement('a');
  row.className='row';a.className='tag';a.textContent=(ranked?(i+1)+'位　':'')+'#'+n;
  a.href='https://note.com/hashtag/'+encodeURIComponent(n);a.target='_blank';a.rel='noopener';
  row.append(a);box.append(row);shown++;
 });
 if(!shown)box.textContent=names.length?'検索条件に一致なし':'なし';
}
function render(){
 const d=data.days.find(x=>x.day===$('day').value);if(!d)return;
 $('status').textContent=d.day+' の観測結果';
 $('newCount').textContent=d.new.length.toLocaleString();
 $('addedCount').textContent=d.topic?d.topic.added.length.toLocaleString():'—';
 $('removedCount').textContent=d.topic?d.topic.removed.length.toLocaleString():'—';
 $('scope').textContent=d.topic?'比較日 '+d.topic.previous_day+' ／ 共通 '+d.topic.common_pages+'カテゴリ'+(d.topic.excluded_pages.length?' ／ 片方のみ観測（比較除外）：'+d.topic.excluded_pages.join('、'):''):'比較可能なカテゴリ観測データなし。';
 list('newRows',d.new);list('addedRows',d.topic?.added);list('removedRows',d.topic?.removed);
 $('trendTime').textContent=d.trend_observed_at?'観測 '+d.trend_observed_at.replace('T',' '):'観測時刻未記録'+(d.trend_ranks&&d.trend_ranks.length<5?'（取得不完全）':'');
 list('rankRows',d.trend_ranks,true);list('trendAdded',d.trend?.added);list('trendRemoved',d.trend?.removed);
 list('contestAdded',d.contest?.added);list('contestRemoved',d.contest?.removed);
}
$('day').addEventListener('change',render);$('query').addEventListener('input',render);
(async()=>{try{
 const r=await fetch('changes.json',{cache:'no-cache'});if(!r.ok)throw Error('HTTP '+r.status);
 data=await r.json();if(!Array.isArray(data.days)||!data.days.length)throw Error('日付データなし');
 for(const d of data.days){const o=document.createElement('option');o.value=d.day;o.textContent=d.day;$('day').append(o);}
 render();
}catch(e){$('status').textContent='読み込みエラー：'+e.message;}})();
