'use strict';
const $=id=>document.getElementById(id);
let dataset=null,categories=[],limit=30;
const controls=['count','mode','official'];
function options(categories=[]){return {count:Number($('count').value),mode:$('mode').value,official:$('official').checked,categories};}
function fullPrompt(){return RoyalPrompt.inline(dataset,options());}
function updatePrompt(){
 if(!dataset){$('prompt').value='データ読み込み中…';return;}
 const packed=fullPrompt(),n=RoyalPrompt.selectRows(dataset,options()).length;
 $('prompt').value=packed;
 $('packSize').textContent=n.toLocaleString()+'件収録 / 約'+packed.length.toLocaleString()+'文字（AIの入力上限はサービス・モデルによって異なります）';
 $('copy').disabled=false;$('savePrompt').disabled=false;
}
for(const id of controls)$(id).addEventListener('change',updatePrompt);
async function copyText(packed,label){
 try{
  if(!navigator.clipboard?.writeText)throw Error('clipboard unavailable');
  await navigator.clipboard.writeText(packed);
  $('copyStatus').textContent=label+'をコピーしました。AIに貼り付けてください。';
 }catch{
  $('prompt').closest('details').open=true;$('prompt').value=packed;$('prompt').focus();$('prompt').select();$('copyStatus').textContent='自動コピーできませんでした。選択した文章を手動でコピーしてください。';
 }
}
$('copy').addEventListener('click',()=>{if(dataset)copyText(fullPrompt(),'全タグ入りプロンプト');});
$('savePrompt').addEventListener('click',()=>{
 if(!dataset)return;
 const url=URL.createObjectURL(new Blob([fullPrompt()],{type:'text/plain;charset=utf-8'}));
 const link=document.createElement('a');link.href=url;link.download='ROYAL-TAG-MAKER-'+dataset.as_of+'.txt';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
$('copyUrl').addEventListener('click',()=>copyText(RoyalPrompt.urlPrompt(options(),location.href),'URL取得版'));
$('copyPack').addEventListener('click',()=>{
 if(!dataset){$('copyStatus').textContent='データの読み込みを確認してください。';return;}
 const chosen=[...new Set(['packCat1','packCat2','packCat3'].map(id=>$(id).value).filter(Boolean))];
 if(!chosen.length){$('copyStatus').textContent='記事に合うジャンルを1つ以上選択してください。';return;}
 copyText(RoyalPrompt.inline(dataset,options(chosen)),'軽量版プロンプト（'+RoyalPrompt.selectRows(dataset,options(chosen)).length+'件）');
});
function node(tag,text,cls){const el=document.createElement(tag);if(text!==null)el.textContent=text;if(cls)el.className=cls;return el;}
function renderOfficialTrend(){
 const t=dataset.official_trend||{}, box=$('officialTrendRows');
 box.replaceChildren();
 $('officialTrendStatus').textContent=t.current?'観測 '+(t.observed_at?t.observed_at.replace('T',' '):t.as_of):t.as_of?'今回未確認・最終観測 '+t.as_of+'（参考）':'初回収集待ち';
 if(t.observed_at&&Date.now()-Date.parse(t.observed_at)>4*3600000)$('officialTrendStatus').textContent+=' ｜ ⚠ 最終観測から4時間超・更新状況を確認してください';
 for(const [i,tag] of (t.tags||[]).entries()){
  const row=node('div',null,'row'),a=node('a',(i+1)+'位　#'+tag,'tag');
  a.href='https://note.com/tag/'+encodeURIComponent(tag);a.target='_blank';a.rel='noopener';
  row.append(a);const r=t.records?.[tag];if(r)row.append(node('p',r.label+' ｜ 最長 '+r.best_streak+'回連続・最高 '+r.best_rank+'位','muted'));box.append(row);
 }
 if(t.tracking_since)$('officialTrendStatus').textContent+=' ｜ 出場記録開始 '+t.tracking_since.slice(0,10);
}
function render(){
 if(!dataset)return;
 const q=$('search').value.normalize('NFKC').toLowerCase().trim(),cat=$('category').value,f=$('filter').value,s=$('sort').value;
 const list=dataset.tags.filter(r=>(!q||[r.tag,...r.all_categories].join(' ').normalize('NFKC').toLowerCase().includes(q))&&(!cat||r.all_categories.includes(cat))&&(f==='all'||f==='evergreen'&&r.evergreen||f==='current'&&r.categories.length||f==='officialTrend'&&r.official_trend_rank||f==='rising'&&r.kind==='急上昇'||f==='wins'&&r.congrats||f==='official'&&r.contest==='listed'));
 const score=r=>s==='postCount'?r.post_count:s==='momentum'?r.momentum:s==='category'?r.category_count:s==='genre'?r.genre_count:r.trend_score;
 list.sort((a,b)=>s==='fresh'?b.last_seen.localeCompare(a.last_seen):(score(b)??-Infinity)-(score(a)??-Infinity)||a.tag.localeCompare(b.tag,'ja'));
 const rows=$('rows');rows.replaceChildren();
 for(const r of list.slice(0,limit)){
  const item=node('article',null,'row'),left=node('div',null),right=node('div',r.trend_score===null?'—':String(r.trend_score),'score');
  right.append(node('small','注目度 / 100'));
  const name=node('a','#'+r.tag,'tag');name.href='https://note.com/hashtag/'+encodeURIComponent(r.tag);name.target='_blank';name.rel='noopener';
  left.append(name,node('div',(r.categories.length?r.categories.join(' / '):'直近掲載なし・未確認')+'｜'+r.category_count+'カテゴリ / '+r.genre_count+'ジャンル｜最終 '+r.last_seen,'meta'));
  for(const t of [r.evergreen?'定番タグ・1万件以上':null,r.official_trend_rank?'🔥 公式急上昇 '+r.official_trend_rank+'位':null,r.kind,r.congrats?'🏆 獲得報告あり':null,r.contest==='listed'?'公式一覧掲載':r.contest==='previously_listed'?'過去公式掲載':null].filter(Boolean))left.append(node('span',t,'pill'));
  const d=node('details',null);d.append(node('summary','評価の内訳'),node('p','7日掲載率 '+(r.frequency7??'未計測')+' / 30日掲載率 '+(r.frequency30??'未計測')+' / 前週差 '+(r.momentum??'未計測')+' / 観測順 '+(r.position_score??'未計測')+' / 評価可能重み '+r.score_weight+'/100 / 初回 '+r.first_seen+' / 履歴カテゴリ '+r.all_categories.join('・')));
  d.append(node('p','掲載ページ数: '+(r.observed_page_count??'未確認')+' / 実質カテゴリ数: '+r.category_count+' / 横断ジャンル: '+(r.genres.join('・')||'なし・未確認')));
  if(r.count_evidence){const e=r.count_evidence,p=node('p','過去の公開記事数 '+r.post_count.toLocaleString()+'件（'+e.index_age+'、確認日 '+e.checked_on+'） '),link=node('a','出典');link.href=e.source_url;link.target='_blank';link.rel='noopener';p.append(link);d.append(p);}
  if(r.interest_url){const link=node('a','noteの興味・関心トピック ↗');link.href=r.interest_url;link.target='_blank';link.rel='noopener';d.append(link);}
  if(r.topic_days?.length)d.append(node('p','掲載日: '+r.topic_days.join('、')));if(r.trend_history?.length)d.append(node('p','注目度履歴: '+r.trend_history.map(([day,score])=>day+' '+score+'点').join(' / ')));left.append(d);item.append(left,right);rows.append(item);
 }
 $('results').textContent=list.length+'件中 '+Math.min(limit,list.length)+'件表示';
 $('more').hidden=list.length<=limit;
}
for(const id of ['search','category','filter','sort'])$(id).addEventListener(id==='search'?'input':'change',()=>{limit=30;render()});
$('more').addEventListener('click',()=>{limit+=30;render()});
$('exportCat').addEventListener('change',()=>{const r=categories.find(c=>c.category===$('exportCat').value);$('exportLink').hidden=!r;if(r)$('exportLink').href=r.path;});
async function load(){
 updatePrompt();
 try{
  const res=await fetch('tags.json',{cache:'no-cache'});if(!res.ok)throw Error('HTTP '+res.status);dataset=await res.json();
  if(!Array.isArray(dataset.tags)||dataset.count!==dataset.tags.length)throw Error('件数不一致');
  updatePrompt();
  renderOfficialTrend();
  $('total').textContent=dataset.count.toLocaleString();$('wins').textContent=dataset.tags.filter(r=>r.congrats).length;$('days').textContent=dataset.history_days;
  const c=dataset.collection;$('status').textContent='最終更新 '+dataset.as_of+' ｜ トピック '+(c.topic_pages_ok??'—')+'/'+(c.topic_pages_total??'—')+'ページ ｜ 警告 '+(c.errors?.length??'—')+'件';
  $('notice').textContent=(dataset.comparison_ready?'前週比較が可能です。':'比較履歴蓄積中。急上昇判定は未確定です。')+(dataset.legacy?' 初期データは重複除外済み累積カテゴリの暫定値。同日掲載ページ数は未確認。':'')+' 掲載指標であり、実際の閲覧数・スキ・獲得確率ではありません。';
  render();
  const cats=await fetch('categories.json',{cache:'no-cache'});if(!cats.ok)throw Error('カテゴリ取得失敗');categories=await cats.json();
  for(const r of categories)for(const id of ['category','exportCat','packCat1','packCat2','packCat3']){const o=node('option',r.category+' ('+r.count+')');o.value=r.category;$(id).append(o);}
 }catch(e){if(!dataset){$('packSize').textContent='読み込みに失敗しました。再読み込みしてください。';}$('status').textContent='データ読み込みエラー：'+e.message; $('notice').textContent='データの更新を確認してください。';}
}
load();
