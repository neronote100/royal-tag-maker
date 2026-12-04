"""Build public static data. No network or AI API required."""
import csv, json, shutil
from pathlib import Path
from datetime import date, timedelta
ROOT=Path(__file__).resolve().parent

# Editorial classification for scoring, not official note taxonomy.
GENRE_GROUPS={"暮らし・日常":["ライフスタイル","住まい・暮らし","レビュー","健康・医療","子育て","恋愛・結婚・離婚","占い・心理","ペット","美容","ファッション"],"社会・公共":["社会問題・時事","国内ニュース","人物・社会","地域・行政"],"ビジネス・経済":["政治・経済","ビジネス","投資・マネー"],"科学・IT":["科学・テクノロジー","コンピュータ・IT","AI・機械学習","AI","プログラミング","ガジェット"],"エンタメ":["エンタメ全般","マンガ","アニメ","映画・ドラマ","ゲーム","音楽"],"スポーツ":["スポーツ","野球","サッカー","競馬","競輪","ボートレース"],"趣味・お出かけ":["ホビー","旅行・お出かけ","料理・グルメ","アウトドア"],"創作・アート":["やってみた","創作全般","小説","デザイン","DIY","ハンドメイド","写真","アート・デザイン","文学・文芸"],"学び・キャリア":["キャリア","インタビュー・対談","教育・学び","人文・思想","語学","本レビュー"]}
GENRES={cat:genre for genre,cats in GENRE_GROUPS.items() for cat in cats}
ALIASES={'AI（追加ページ）':'AI'}

def canonical_categories(cats):
    return sorted({ALIASES.get(c,c) for c in cats})

def genre_names(cats):
    return sorted({GENRES[c] for c in canonical_categories(cats) if c in GENRES})

def normalize_snapshot(s):
    pages={}
    for c,ns in s['pages'].items():
        target=pages.setdefault(ALIASES.get(c,c),[])
        target.extend(n for n in ns if n not in target)
    return {**s,'pages':pages}

def trend_slot(stamp):
    """Three-hour JST observation slots, starting at minute 27."""
    from datetime import datetime, timezone
    return int((datetime.fromisoformat(stamp).timestamp()+9*3600-27*60)//10800)

def advance_trend_records(ledger, stamp, names):
    """Count observed appearances, not unobservable actual note update events."""
    if len(names)<19 or len(set(names))!=len(names): return {}
    previous=ledger.get('last_observed')
    if previous and stamp<=previous: return {}
    records=ledger.setdefault('records',{})
    prior=set(ledger.get('last_ranks',[]))
    contiguous=bool(previous and 0<=trend_slot(stamp)-trend_slot(previous)<=1)
    slot=trend_slot(stamp)
    result={}
    for rank,n in enumerate(names,1):
        r=records.setdefault(n,dict(appearances=0,observations=0,streak=0,best_streak=0,best_rank=rank,first_seen=stamp,last_seen=None,last_slot=None,return_days=None,return_kind='first'))
        old=r['last_seen']
        if n not in prior:
            r['appearances']+=1
            r['streak']=1
            r['return_days']=(date.fromisoformat(stamp[:10])-date.fromisoformat(old[:10])).days if old else None
            r['return_kind']='return' if old else 'first'
        elif not contiguous:
            r['streak']=1
            r['return_kind']='gap'
        elif r['last_slot']!=slot:
            r['streak']+=1
        r['observations']+=1
        r['best_streak']=max(r['best_streak'],r['streak'])
        r['best_rank']=min(r['best_rank'],rank)
        r['last_seen']=stamp
        r['last_slot']=slot
        if n in prior and contiguous:
            label=f"{r['streak']}回連続・通算{r['appearances']}度目" if r['streak']>1 else f"前回も掲載・通算{r['appearances']}度目"
        elif r['return_kind']=='gap':
            label=f"前回も掲載（観測欠落あり）・通算{r['appearances']}度目"
        elif r['return_kind']=='first':
            label='記録上の初登場'
        else:
            gap=r['return_days']
            label=('同日再登場' if gap==0 else f'{gap}日ぶり')+f"・通算{r['appearances']}度目"
        r['label']=label
        result[n]=dict(r)
    ledger['last_observed']=stamp
    ledger['last_ranks']=list(names)
    ledger.setdefault('tracking_since',stamp)
    return result

def trend_records(state):
    # Replay retained samples on a compact lifetime checkpoint; never count partial historical lists.
    import copy
    ledger=copy.deepcopy(state.get('official_trend_record_archive',{}))
    timeline={}
    for stamp,sample in sorted(state.get('official_trend_samples',{}).items()):
        records=advance_trend_records(ledger,stamp,sample['ranks'])
        if records: timeline[stamp]=records
    return ledger,timeline

def report(state):
    tags=state['tags']
    snapshots={d:normalize_snapshot(s) for d,s in state.get('topic_observations',{}).items()}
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
    trend_history=state.get('official_trend_history',{})
    collection=state.get('last_collection',{})
    trend_day=max(trend_history,default=None)
    trend_status=state.get('official_trend_status')
    trend_current=bool(trend_day and (trend_day>=collection.get('day','')) and (trend_status.get('ok') if trend_status else collection.get('official_trend_ok')))
    official_ranks={n:i for i,n in enumerate(trend_history.get(trend_day,[]) if trend_current else [],1)}
    ledger,record_timeline=trend_records(state)
    rows=[]
    for n,t in tags.items():
        old=t.get('topic_days',[])
        cats=canonical_categories(c for c,_ in latest.get(n,[])) if current else (canonical_categories(t['topic_categories']) if day in old else [])
        genres=genre_names(cats)
        positions=[v for _,v in latest.get(n,[])]
        rank=round(100*max(positions)) if positions else None
        frequency=round(100*rcount.get(n,0)/len(recent)) if recent else None
        monthly=round(100*mcount.get(n,0)/len(month)) if month else None
        momentum=round(100*(rc.get(n,0)/len(recent)-pc.get(n,0)/len(prior))) if compare else None
        last=old[-1] if old else None
        freshness=max(0,100-10*(today-date.fromisoformat(last)).days) if last else None
        cross=min(100,round(len(cats)*100/5)) if cats else (0 if current and current.get('complete') else None)
        # Reward genuinely different fields more than repeated adjacent pages.
        breadth=min(100,round(len(genres)*100/4)) if genres else (0 if current and current.get('complete') else None)
        parts=[(frequency,25),(None if momentum is None else max(0,momentum),30),(rank,20),(cross,5),(breadth,10),(freshness,10)]
        usable=[(v,w) for v,w in parts if v is not None]
        score=round(sum(v*w for v,w in usable)/sum(w for v,w in usable)) if usable else None
        evidence=t.get('count_evidence')
        post_count=evidence.get('count') if evidence else None
        evergreen=type(post_count) is int and post_count>=10000
        if evergreen and not old and not cats:
            score=None
            usable=[]
        official_rank=official_ranks.get(n)
        base_score=score
        if official_rank: score=max(score or 0,max(50,105-5*official_rank) if official_rank<=5 else max(50,80-2*(official_rank-5)))
        kind='急上昇' if momentum is not None and momentum>=25 else '下降' if momentum is not None and momentum<=-25 else '定番' if len(month)>=10 and monthly is not None and monthly>=70 else '注目候補' if cats else '履歴のみ'
        # A missing listing is not proof of contest closure.
        official='listed' if t['contest_current'] else 'previously_listed' if t['contest_ever'] else 'none'
        rows.append(dict(tag=n,evergreen=evergreen,post_count=post_count,count_evidence=evidence,interest_url=t.get('interest_url'),trend_score=score,base_trend_score=base_score,official_trend_rank=official_rank,momentum=momentum,frequency7=frequency,frequency30=monthly,position_score=rank,categories=cats,all_categories=canonical_categories(t['topic_categories']),raw_categories=t['topic_categories'],genres=genres,all_genres=genre_names(t['topic_categories']),observed_page_count=len(cats) if current else None,category_count=len(cats),genre_count=len(genres),congrats=bool(t['congrats_reported']),contest=official,last_seen=t['last_seen'],last_topic=last,kind=kind,first_seen=t['first_seen'],hashtag_verified=t.get('hashtag_usable_verified'),score_weight=sum(w for _,w in usable),topic_days=old[-30:],trend_history=[[d,s['scores'][n]] for d,s in sorted(snapshots.items()) if n in s.get('scores',{})][-30:]))
    rows.sort(key=lambda r:(r['trend_score'] is None,-(r['trend_score'] or 0),r['tag']))
    return dict(schema=4,evergreen_count=sum(r['evergreen'] for r in rows),official_trend=dict(as_of=trend_day,observed_at=state.get('official_trend_times',{}).get(trend_day),current=trend_current,tags=trend_history.get(trend_day,[]),history=trend_history,records=record_timeline.get(ledger.get('last_observed'),{}),tracking_since=ledger.get('tracking_since')),as_of=max(state.get('last_collection',{}).get('day',day),trend_day or day),topic_as_of=day,count=len(rows),history_days=len(month),comparison_ready=compare,recent_days=len(recent),prior_days=len(prior),collection=state.get('last_collection',{}),legacy=current is None,weights=dict(frequency7=25,momentum=30,position=20,cross_category=5,cross_genre=10,freshness=10),genre_groups=GENRE_GROUPS,notes='公式急上昇の当日観測順位に応じ注目度の最低値100/95/90/85/80（6位以降は2点ずつ減少、下限50）を適用。取得失敗時は加点なし。ジャンルは独自9分類。AI（追加ページ）はAIに統合。初期値は累積カテゴリで、同日掲載ページ数は未確認。掲載データの指標。閲覧数・スキ・コングラ獲得確率ではない。欠測項目は除外して再配点。順位は観測順であり公式順位ではない。過去掲載は終了確定ではない。',tags=rows)

def daily_changes(state):
    """Compare only successfully observed common pages; missing pages are not removals."""
    snaps={d:normalize_snapshot(s) for d,s in state.get('topic_observations',{}).items()}
    trends=state.get('official_trend_history',{})
    contests=state.get('contest_history',{})
    times=state.get('official_trend_times',{})
    days=sorted(set(snaps)|set(trends)|set(contests)|{t['first_seen'] for t in state['tags'].values()})
    def compare_lists(history,day,require_full=False):
        prev=max((d for d in history if d<day),default=None)
        if day not in history or not prev: return None
        a,b=history[prev],history[day]
        if require_full and (len(a)<19 or len(b)<19): return None
        return dict(previous_day=prev,added=sorted(set(b)-set(a)),removed=sorted(set(a)-set(b)))
    ledger,timeline=trend_records(state)
    result=[]
    for day in days[-60:]:
        new=sorted(n for n,t in state['tags'].items() if t['first_seen']==day)
        prev=max((d for d in snaps if d<day and snaps[d].get('complete')),default=None)
        topic=None
        if prev and day in snaps and snaps[day].get('complete'):
            before,after=snaps[prev]['pages'],snaps[day]['pages']
            common=sorted(set(before)&set(after))
            if common:
                a=set().union(*(set(before[k]) for k in common))
                b=set().union(*(set(after[k]) for k in common))
                topic=dict(previous_day=prev,common_pages=len(common),excluded_pages=sorted(set(before)^set(after)),added=sorted(b-a),removed=sorted(a-b))
        result.append(dict(day=day,new=new,topic=topic,trend=compare_lists(trends,day,True),trend_ranks=trends.get(day),trend_observed_at=times.get(day),trend_samples=[dict(observed_at=k,ranks=v['ranks'],records=timeline.get(k,{})) for k,v in sorted(state.get('official_trend_samples',{}).items(),reverse=True) if k[:10]==day],contest=compare_lists(contests,day)))
    return dict(as_of=state.get('last_collection',{}).get('day'),tracking_since=ledger.get('tracking_since'),trend_records=ledger.get('records',{}),days=result[::-1])

def write_site():
    state=json.loads((ROOT/'data/master.json').read_text(encoding='utf-8'))
    d=report(state)
    out=ROOT/'public'
    shutil.copytree(ROOT/'site',out,dirs_exist_ok=True)
    (out/'changes.json').write_text(json.dumps(daily_changes(state),ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    (out/'tags.json').write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    cols=['tag','trend_score','momentum','frequency7','frequency30','position_score','categories','congrats','contest','last_seen','kind','score_weight','category_count','genre_count','genres','observed_page_count','official_trend_rank','base_trend_score','evergreen','post_count']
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
    # AI-friendly, bounded plain-text pages. Keep full exports for offline use.
    ai_dir=out/'ai'
    ai_dir.mkdir(exist_ok=True)
    manifest=[]
    fields=['tag','trend_score','momentum','congrats','contest','score_weight','category_count','genre_count','official_trend_rank','evergreen','post_count']
    def pack(key,label,rows,chunk_size=35):
        chunks=[]
        for i in range(0,len(rows),chunk_size):
            part=rows[i:i+chunk_size]
            path=f'ai/{key}-{i//chunk_size+1}.txt'
            # JSON lines keep delimiters inside tag names unambiguous.
            head=f"ROYAL TAG MAKER | {d['as_of']} | {label} | {len(part)} rows | part {i//chunk_size+1}/{(len(rows)+chunk_size-1)//chunk_size}"
            payload='\n'.join([head,json.dumps(fields,ensure_ascii=False),*[json.dumps([r[k] for k in fields],ensure_ascii=False,separators=(',',':')) for r in part],f'END {len(part)} rows'])+'\n'
            (out/path).write_text(payload,encoding='utf-8')
            chunks.append({'path':path,'count':len(part)})
        manifest.append({'key':key,'label':label,'count':len(rows),'parts':chunks})
    for i,cat in enumerate(cats):
        pack(f'c{i}',cat,[r for r in d['tags'] if cat in r['all_categories']])
    pack('trending','note公式急上昇',[r for r in sorted(d['tags'],key=lambda r:r['official_trend_rank'] or 999) if r['official_trend_rank']])
    pack('evergreen','定番タグ（過去の公開記事数1万件以上）',[r for r in d['tags'] if r['evergreen']])
    pack('wins','コングラ報告実績',[r for r in d['tags'] if r['congrats']])
    pack('official','公式一覧掲載',[r for r in d['tags'] if r['contest']=='listed'])
    pack('general','カテゴリ未分類・公式枠除外',[r for r in d['tags'] if not r['all_categories'] and r['contest']!='listed'])
    pack('all','全タグ候補',d['tags'])
    (out/'ai-manifest.json').write_text(json.dumps({'as_of':d['as_of'],'count':d['count'],'fields':fields,'groups':manifest},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    # Short index uses predictable paths, not the full manifest.
    guide=[f"ROYAL TAG MAKER | as_of={d['as_of']} | count={d['count']} | comparison_ready={d['comparison_ready']}",
           '各グループは最大35件/ページ。URL: ai/{key}-{page}.txt (page=1..parts)。各行はJSON配列。末尾 END 件数 を確認。',
           'columns: '+','.join(fields),'trend_scoreとmomentumは観測指標、null=未計測。score_weight=評価可能な配点合計。category_count=重複除外カテゴリ数、genre_count=独自9分類の横断数（初期は累積カテゴリの暫定値）。official_trend_rank=note公式急上昇順位、nullは現行観測なし。順位に応じ注目度の最低値100/95/90/85/80を適用。evergreen=trueは過去の公開記事数1万件以上を確認した定番タグ。post_countは過去の観測値で現時点の件数・利用者数ではない。congrats=falseは未報告。contest=listedは公式一覧掲載、previously_listedは過去掲載（終了確定ではない）。',
           'key | label | count | parts']
    guide += [f"{g['key']} | {g['label']} | {g['count']} | {len(g['parts'])}" for g in manifest]
    (out/'ai-index.txt').write_text('\n'.join(guide)+f"\nEND {len(manifest)} groups\n",encoding='utf-8')
    print(f"Built {d['count']} tags, {len(cats)} category files; history {d['history_days']} days")
if __name__=='__main__': write_site()
