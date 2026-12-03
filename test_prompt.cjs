const assert=require('node:assert/strict');
const fs=require('node:fs');
const p=require('./site/prompt.js');
const data=JSON.parse(fs.readFileSync('public/tags.json','utf8'));
const options={count:8,mode:'balanced',official:true};
function verify(rows){
 const packed=p.compact(rows),restored=new Map();
 for(const line of packed.split('\n').filter(Boolean)){
  const [score,weight,win,official,momentum,names]=JSON.parse(line);
  assert(names.length<=30);
  for(const name of names){assert(!restored.has(name));restored.set(name,[score,weight,win,official,momentum]);}
 }
 assert.equal(restored.size,rows.length);
 for(const r of rows)assert.deepEqual(restored.get(r.tag),[r.trend_score,r.score_weight,r.congrats?1:0,({none:0,listed:1,previously_listed:2})[r.contest],r.momentum]);
}
const all=p.selectRows(data,options);
assert.equal(all.length,data.count);
verify(all);
const noOfficial=p.selectRows(data,{...options,official:false});
assert(noOfficial.every(r=>r.contest==='none'));
verify(noOfficial);
const cats=[data.tags.find(r=>r.all_categories.length).all_categories[0]];
const light=p.selectRows(data,{...options,categories:cats});
assert(light.length<all.length);
verify(light);
const packed=p.inline(data,options);
assert(packed.endsWith('END '+data.count+' tags'));
assert(!packed.includes('https://'));
assert(packed.includes('親和性50・トレンド25・コングラ報告実績25'));
assert(p.inline(data,{...options,mode:'trend'}).includes('親和性50・トレンド40・コングラ報告実績10'));
assert(p.urlPrompt(options,'https://example.org/').includes('https://example.org/ai-index.txt'));
assert.throws(()=>p.selectRows({...data,count:0},options));
verify([{tag:'引用符"と|改行\n文字',trend_score:null,score_weight:0,congrats:false,contest:'none',momentum:null}]);
const raw=all.map(r=>JSON.stringify([r.tag,r.trend_score,r.momentum,r.congrats,r.contest,r.score_weight,r.category_count,r.genre_count])).join('\n');
console.log('Full prompt:',packed.length,'UTF-16 chars;',Buffer.byteLength(packed),'UTF-8 bytes; tags:',all.length);
console.log('Original per-tag JSON rows:',raw.length,'chars; grouped rows:',p.compact(all).length,'chars; reduction:',(100*(1-p.compact(all).length/raw.length)).toFixed(1)+'%');
console.log('No official:',noOfficial.length,'tags; lightweight example:',light.length,'tags;',p.inline(data,{...options,categories:cats}).length,'chars');
console.log('All exact names and score metadata round-trip verified');

const rankedFixture={...data,tags:data.tags.map((r,i)=>({...r,official_trend_rank:i===0?1:null}))};
assert(p.inline(rankedFixture,options).includes(JSON.stringify([[1,data.tags[0].tag]])));
assert(p.urlPrompt(options,'https://example.org/').includes('trending'));

// note editor allows at most 30 tags per article, including official topics.
assert.equal(p.MAX_TAGS,30);
for(const [input,expected] of [[5,5],[8,8],[10,10],[20,20],[30,30],[50,30],[1000,30],[30.9,30],[0,8],[-1,8],[NaN,8],[Infinity,8]]){
 assert.equal(p.normalizeCount(input),expected);
 for(const output of [p.inline(data,{...options,count:input}),p.inline(data,{...options,count:input,categories:cats}),p.urlPrompt({...options,count:input},'https://example.org/')]){
  assert(output.includes('選定数は最大'+expected+'個'));
  assert(output.includes('公式お題を含めた総数'));
  assert(output.includes('投稿上限30個'));
  assert(!output.includes('10個超は探索候補'));
 }
}
const html=fs.readFileSync('public/index.html','utf8');
const countSelect=html.match(/<select id="count">([\s\S]*?)<\/select>/)[1];
assert.deepEqual([...countSelect.matchAll(/<option(?: selected)?>(\d+)<\/option>/g)].map(m=>Number(m[1])),[5,8,10,20,30]);
console.log('30-tag cap verified across all prompt modes and selector');

const evergreenRows=data.tags.filter(r=>r.evergreen);
assert(evergreenRows.some(r=>r.tag==='メンバーシップ'&&r.post_count>=10000));
assert(evergreenRows.some(r=>r.tag==='noteメンバーシップ'&&r.post_count>=10000));
assert(evergreenRows.every(r=>r.count_evidence&&r.post_count>=10000));
const lightEvergreen=p.selectRows(data,{...options,categories:['__not_a_category__']});
assert(evergreenRows.every(r=>lightEvergreen.some(x=>x.tag===r.tag)));
assert(p.inline(data,options).includes('定番タグ（タグ名,過去の観測記事数）:'));
assert(p.urlPrompt(options,'https://example.org/').includes('evergreen'));
console.log('Evergreen evidence verified:',evergreenRows.length,'tags');
