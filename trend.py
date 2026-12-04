"""Independent public trend collector; shared write lock with Royal Tag Daily."""
import os, sys
from datetime import datetime, timedelta
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit
import requests
from build_site import advance_trend_records, trend_records
from collect import BASE, UA, JST, STATE, DATA, read, save, collect_topics_browser, merge_official_trend

PENDING=DATA/'trend_pending.json'
SITE='https://royal-tag-maker.nero-prince.workers.dev/'

def record(state,names,observed_at):
    if len(names)<19 or len(set(names))!=len(names): raise ValueError('Incomplete or duplicate ranks')
    day=observed_at[:10]
    samples=state.setdefault('official_trend_samples',{})
    previous=max(samples,default=None)
    old=samples[previous]['ranks'] if previous else []
    delta=merge_official_trend(state,names,day)
    state.setdefault('official_trend_times',{})[day]=observed_at
    state['official_trend_times']={d:v for d,v in state['official_trend_times'].items() if d in state['official_trend_history']}
    samples[observed_at]={'ranks':names,'source':'rendered public trend page; bounded scroll'}
    cutoff=(datetime.fromisoformat(day)-timedelta(days=59)).date().isoformat()
    archive=state.setdefault('official_trend_record_archive',{})
    for k,v in sorted(samples.items()):
        if k[:10]<cutoff: advance_trend_records(archive,k,v['ranks'])
    state['official_trend_samples']={k:v for k,v in samples.items() if k[:10]>=cutoff}
    _,timeline=trend_records(state)
    state['official_trend_status']={'ok':True,'observed_at':observed_at}
    return dict(observed_at=observed_at,records=timeline.get(observed_at,{}),ranks=names,previous=previous,entered=[n for n in names if n not in old] if previous else [],left=[n for n in old if n not in names],changed=names!=old,new=delta['new'])

def collect():
    if PENDING.exists(): raise RuntimeError('Deliver previous pending trend notification first')
    r=requests.get(BASE+'/robots.txt',headers={'User-Agent':UA},timeout=20,allow_redirects=False)
    if r.status_code!=200: raise RuntimeError('robots.txt unavailable')
    robots=RobotFileParser();robots.parse(r.content.decode('utf-8-sig').splitlines())
    _,errors,_,_,names,error,stamp=collect_topics_browser([],robots)
    if error or errors or len(names)<19 or not stamp:
        raise RuntimeError(error or str(errors) or 'Incomplete trend sample; previous data preserved')
    state=read(STATE)
    delta=record(state,names,stamp)
    save(STATE,state)
    save(PENDING,delta)
    print(f'Official trend refreshed: {len(names)} ranks, {len(delta["new"])} new DB tags; changed={delta["changed"]}')
    for i,n in enumerate(names,1): print(f'{i}: {n}')

def notify():
    if not PENDING.exists(): return
    d=read(PENDING)
    url=os.environ.get('DISCORD_WEBHOOK_URL','')
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname!='discord.com' or not u.path.startswith('/api/webhooks/'):
        raise RuntimeError('Discord webhook configuration missing')
    def show(names): return '、'.join('#'+n[:50] for n in names[:8]) + (f' ほか{len(names)-8}件' if len(names)>8 else '') if names else 'なし'
    ranks='\n'.join(f"{i}位 #{n[:45]}｜{d.get('records',{}).get(n,{}).get('label','記録未集計')}" for i,n in enumerate(d['ranks'][:10],1))
    msg=f"🌙 ROYAL TAG MAKER｜急上昇更新\n観測 {d['observed_at'].replace('T',' ')} ／ {len(d['ranks'])}件\n全順位・差分 {SITE}changes.html\n{ranks}"
    if not d.get('changed',True):
        msg=f"🌙 ROYAL TAG MAKER｜急上昇チェック完了\n観測 {d['observed_at'].replace('T',' ')} ／ {len(d['ranks'])}件\n前回から順位・掲載タグともに変化なし\n全順位・差分 {SITE}changes.html"
    elif d['previous']: msg+=f"\n新規ランクイン: {show(d['entered'])}\n圏外: {show(d['left'])}"
    else: msg+='\n初回の全順位観測（以前の不完全な記録とは比較しない）'
    if not d.get('changed',True) and d.get('records'):
        msg+='\n'+ '\n'.join(f"#{n[:35]}｜{d['records'][n]['label']}" for n in d['ranks'][:3] if n in d['records'])
    try:
        r=requests.post(url,params={'wait':'true'},json={'content':msg[:1900],'allowed_mentions':{'parse':[]}},timeout=20,allow_redirects=False)
    except requests.RequestException:
        raise RuntimeError('Discord connection failed (URL redacted)') from None
    if r.status_code not in (200,204): raise RuntimeError(f'Discord HTTP {r.status_code}')
    PENDING.unlink()
    print('Trend Discord notification sent')

if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ('collect','notify'): sys.exit('Usage: trend.py collect|notify')
    {'collect':collect,'notify':notify}[sys.argv[1]]()
