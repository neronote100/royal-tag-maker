"""Build public static data. No network or AI API required."""
import csv, json, shutil
from pathlib import Path
from datetime import date, timedelta
ROOT=Path(__file__).resolve().parent

def report(state):
    tags=state['tags']
    snapshots=state.get('topic_observations',{})
    day=state.get('topic_snapshot_date') or state['last_collection']['day']
    today=date.fromisoformat(day)
    recent=[(d,s) for d,s in sorted(snapshots.items()) if s.get('complete') and 0 <= (today-date.fromisoformat(d)).days < 7]
    prior=[(d,s) for d,s in sorted(snapshots.items()) if s.get('complete') and 7 <= (today-date.fromisoformat(d)).days < 14]
    month=[(d,s) for d,s in sorted(snapshots.items()) if s.get('complete') and 0 <= (today-date.fromisoformat(d)).days < 30]
    current=snapshots.get(day)
    # Compare only categories observed successfully on every comparison day.
    common=set.intersection(*(set(s['pages']) for _,s in recent+prior)) if recent and prior else set()
    def counts(window,cats):
        result={}
        for _,s in window:
            found=set()
            for cat,ns in s['pages'].items():
                if cat in cats: found.update(ns)
            for n in found: result[n]=result.get(n,0)+1
        return result
    def seen(window):
        return counts(window,set().union(*(set(s['pages']) for _,s in window)))
    rcount,mcount=seen(recent),seen(month)
    compare=len(recent)>=3 and len(prior)>=3 and bool(common)
    rc,pc=counts(recent,common),counts(prior,common)
    latest={}
    if current:
        for cat,ns in current['pages'].items():
            for i,n in enumerate(ns):
                latest.setdefault(n,[]).append((cat,1-i/max(1,len(ns)-1)))
    rows=[]
    for n,t in tags.items():
        old=t.get('topic_days',[])
        cats=sorted(c for c,_ in latest.get(n,[])) if current else (t['topic_categories'] if day in old else [])
        positions=[v for _,v in latest.get(n,[])]
        rank=round(100*max(positions)) if positions else None
        frequency=round(100*rcount.get(n,0)/len(recent)) if recent else None
        monthly=round(100*mcount.get(n,0)/len(month)) if month else None
        momentum=round(100*(rc.get(n,0)/len(recent)-pc.get(n,0)/len(prior))) if compare else None
        last=old[-1] if old else None
        freshness=max(0,100-10*(today-date.fromisoformat(last)).days) if last else None
        cross=min(100,round(len(cats)*100/5)) if cats else (0 if current and current.get('complete') else None)
        parts=[(frequency,25),(None if momentum is None else max(0,momentum),30),(rank,20),(cross,15),(freshness,10)]
        usable=[(v,w) for v,w in parts if v is not None]
        score=round(sum(v*w for v,w in usable)/sum(w for v,w in usable)) if usable else None
        kind='急上昇' if momentum is not None and momentum>=25 else '下降' if momentum is not None and momentum<=-25 else '定番' if len(month)>=10 and monthly is not None and monthly>=70 else '注目候補' if cats else '履歴のみ'
        # A missing listing is not proof of contest closure.
        official='listed' if t['contest_current'] else 'previously_listed' if t['contest_ever'] else 'none'
        rows.append(dict(tag=n,trend_score=score,momentum=momentum,frequency7=frequency,frequency30=monthly,position_score=rank,categories=cats,all_categories=t['topic_categories'],congrats=bool(t['congrats_reported']),contest=official,last_seen=t['last_seen'],last_topic=last,kind=kind,first_seen=t['first_seen'],hashtag_verified=t.get('hashtag_usable_verified'),score_weight=sum(w for _,w in usable),topic_days=old[-30:],trend_history=[[d,s['scores'][n]] for d,s in sorted(snapshots.items()) if n in s.get('scores',{})][-30:]))
    rows.sort(key=lambda r:(r['trend_score'] is None,-(r['trend_score'] or 0),r['tag']))
    return dict(schema=1,as_of=state.get('last_collection',{}).get('day',day),topic_as_of=day,count=len(rows),history_days=len(month),comparison_ready=compare,recent_days=len(recent),prior_days=len(prior),collection=state.get('last_collection',{}),legacy=current is None,weights=dict(frequency7=25,momentum=30,position=20,cross_category=15,freshness=10),notes='掲載データの指標。閲覧数・スキ・コングラ獲得確率ではない。欠測項目は除外して再配点。順位は観測順であり公式順位ではない。過去掲載は終了確定ではない。',tags=rows)

def write_site():
    state=json.loads((ROOT/'data/master.json').read_text(encoding='utf-8'))
    d=report(state)
    out=ROOT/'public'
    shutil.copytree(ROOT/'site',out,dirs_exist_ok=True)
    (out/'tags.json').write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    cols=['tag','trend_score','momentum','frequency7','frequency30','position_score','categories','congrats','contest','last_seen','kind','score_weight']
    def csvfile(path,rows):
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(cols)
            for r in rows:
                values=['|'.join(r[k]) if isinstance(r[k],list) else r[k] for k in cols]
                # Prevent spreadsheet formula injection from public tag text.
                w.writerow(["'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v for v in values])
    csvfile(out/'tags.csv',d['tags'])
    cats=sorted({c for r in d['tags'] for c in r['all_categories']})
    (out/'categories').mkdir(exist_ok=True)
    index=[]
    for i,cat in enumerate(cats):
        rows=[r for r in d['tags'] if cat in r['all_categories']]
        path=f'categories/{i}.csv'
        csvfile(out/path,rows)
        index.append(dict(category=cat,count=len(rows),path=path))
    (out/'categories.json').write_text(json.dumps(index,ensure_ascii=False),encoding='utf-8')
    # Compact AI data: column definitions + positional records.
    (out/'ai.json').write_text(json.dumps({**{k:v for k,v in d.items() if k!='tags'},'columns':cols,'rows':[[r[k] for k in cols] for r in d['tags']]},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print(f"Built {d['count']} tags, {len(cats)} category files; history {d['history_days']} days")
if __name__=='__main__': write_site()
