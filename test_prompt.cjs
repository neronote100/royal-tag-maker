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

const rankedFixture={...data,tags:data.tags.map((r,i)=>i===0?{...r,official_trend_rank:1}:r)};
assert(p.inline(rankedFixture,options).includes(JSON.stringify([[1,data.tags[0].tag]])));
assert(p.urlPrompt(options,'https://example.org/').includes('trending'));
