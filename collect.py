import json, os, time, sys, re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
from urllib.robotparser import RobotFileParser
import requests
from build_site import report, canonical_categories, daily_changes
from bs4 import BeautifulSoup

DATA = Path(__file__).resolve().parent / 'data'
STATE, PENDING, SEED = [DATA / n for n in ('master.json','pending.json','seed.json')]
JST = timezone(timedelta(hours=9))
UA = 'RoyalTagCollector/1.0'
BASE = 'https://note.com'

def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    tmp.replace(path)

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def normalize(s):
    return s.strip().removeprefix('#').strip()

def taglink(href):
    u=urlsplit(urljoin(BASE,href))
    if u.hostname=='note.com':
        for prefix in ('/tag/','/interests/','/hashtag/'):
            if u.path.startswith(prefix):
                n=unquote(u.path.removeprefix(prefix)).strip('/')
                if n and '/' not in n: return normalize(n)

def parse_topics(html, category_url=''):
    soup=BeautifulSoup(html,'html.parser')
    names=set()
    for h in soup.select('h2,h3'):
        links=h.select('a[href]')
        p=h.parent
        if p and p.name=='a' and p.get('href'): links.append(p)
        for a in links:
            n=taglink(a['href'])
            if n and (h.name=='h2' or normalize(h.get_text(' ',strip=True))==n): names.add(n)
    # Some category cards use a separate link below their section heading.
    headings={normalize(h.get_text(' ',strip=True)) for h in soup.select('h2')}
    for a in soup.select('a[href]'):
        n=taglink(a['href'])
        if n and n in headings and normalize(a.get_text(' ',strip=True)) in (n,'もっとみる','もっと見る'):
            names.add(n)
    # Special editorial pages use linked cards rather than linked headings.
    # Restrict to the main content; global trending/sidebar links are not category topics.
    if urlsplit(category_url).path in ('/topic/keiba','/topic/keirin'):
        for a in soup.select('#main-content a[href][aria-label]'):
            u=urlsplit(urljoin(BASE,a['href']))
            if not u.path.startswith(('/tag/','/hashtag/')): continue
            n=taglink(a['href'])
            label=normalize(a.get('aria-label',''))
            if n and (label==n or (urlsplit(category_url).path=='/topic/keiba' and n in label and '投票ページ' in label)):
                names.add(n)
    return names

def ordered_topics(html, category_url=''):
    names=parse_topics(html,category_url)
    soup=BeautifulSoup(html,'html.parser')
    main=soup.select_one('#main-content') or soup
    result=[]
    for a in main.select('a[href]'):
        n=taglink(a['href'])
        if n in names and n not in result: result.append(n)
    return result+sorted(names-set(result))

def parse_official_trend(html):
    soup=BeautifulSoup(html,'html.parser')
    main=soup.select_one('#main-content')
    if not main or not any(normalize(h.get_text(' ',strip=True))=='急上昇' for h in main.select('h1')):
        return []
    ranked={}
    for a in main.select('section h2 a[href]'):
        n=taglink(a['href'])
        rank=next((int(m.group(1)) for s in a.select('.sr-only') if (m:=re.fullmatch(r'([1-9][0-9]*)位',s.get_text(strip=True)))),None)
        if n and rank:
            if rank in ranked and ranked[rank]!=n: return []
            ranked[rank]=n
    # Navigation shows only the top five; cross-check overlapping main ranks.
    for a in soup.select('nav a[href="/trend"]'):
        if a.get_text(strip=True)!='急上昇': continue
        ol=a.find_next_sibling('ol')
        if not ol: continue
        nav={}
        for li in ol.find_all('li',recursive=False):
            link=li.find('a',href=True)
            if not link: continue
            name=taglink(link['href'])
            rank=next((int(s.get_text(strip=True)) for s in link.select('span') if re.fullmatch('[1-5]',s.get_text(strip=True))),None)
            if name and rank:
                if rank in nav and nav[rank]!=name: return []
                nav[rank]=name
        if sorted(nav)==list(range(1,6)) and len(set(nav.values()))==5:
            if any(nav[i]!=n for i,n in ranked.items() if i in nav): return []
            ranked.update(nav)
            break
    if not ranked or sorted(ranked)!=list(range(1,len(ranked)+1)) or len(set(ranked.values()))!=len(ranked): return []
    return [ranked[i] for i in sorted(ranked)]

def merge_official_trend(state, names, day):
    if not names: return None
    history=state.setdefault('official_trend_history',{})
    prior=max((d for d in history if d<day),default=None)
    previous=history.get(prior,[])
    new=[]
    for n in names:
        if n not in state['tags']:
            new.append(n)
            state['tags'][n]=dict(first_seen=day,last_seen=day,contest_ever=False,contest_current=False,congrats_reported=False,topic_categories=[],topic_days=[],hashtag_usable_verified=None)
        state['tags'][n]['last_seen']=day
    history[day]=names
    cutoff=(datetime.fromisoformat(day)-timedelta(days=59)).date().isoformat()
    state['official_trend_history']={d:v for d,v in history.items() if d>=cutoff}
    return dict(ranks=names,previous_day=prior,previous_complete=len(previous)==5,entered=[n for n in names if n not in previous] if prior else [],left=[n for n in previous if n not in names],new=new)

def parse_contests(html):
    soup=BeautifulSoup(html,'html.parser')
    return {n for h in soup.select('h3,h4,h5') if (s:=h.get_text(' ',strip=True)).startswith('#') and (n:=normalize(s))}

def init(seed):
    tags={}
    for t in seed['tags']:
        tags[t['name']]=dict(first_seen=seed['as_of'],last_seen=seed['as_of'],contest_ever=t['contest_list_member'],contest_current=t['contest_list_member'],congrats_reported=t['congrats_reported'],topic_categories=canonical_categories(t['topic_categories']),topic_days=[seed['as_of']] if t['topic_categories'] else [],hashtag_usable_verified=t.get('hashtag_usable_verified'))
    return dict(tags=tags,contest_snapshot_date=seed['as_of'],topic_snapshot_date=seed['as_of'])

def merge(state,contests,topicmap,day):
    tags=state['tags']; old=set(tags)
    old_contests={n for n,t in tags.items() if t['contest_current']}
    old_topics={n for n,t in tags.items() if t['topic_days'] and t['topic_days'][-1]==state.get('topic_snapshot_date')}
    for n in set(topicmap)|(contests if contests is not None else set()):
        t=tags.setdefault(n,dict(first_seen=day,last_seen=day,contest_ever=False,contest_current=False,congrats_reported=False,topic_categories=[],topic_days=[],hashtag_usable_verified=None))
        t['last_seen']=day
        if n in topicmap:
            t['topic_categories']=canonical_categories(set(t['topic_categories'])|topicmap[n])
            t['topic_days']=sorted(set(t['topic_days'])|{day})
    if contests is not None:
        for n,t in tags.items():
            t['contest_current']=n in contests
            t['contest_ever']=t['contest_ever'] or t['contest_current']
        state['contest_snapshot_date']=day
    if topicmap: state['topic_snapshot_date']=day
    return dict(day=day,total=len(tags),new=sorted(set(tags)-old),contest_added=sorted(contests-old_contests) if contests is not None else [],contest_removed=sorted(old_contests-contests) if contests is not None else [],topic_added=sorted(set(topicmap)-old_topics),topic_count=len(topicmap))

def collect_topics_browser(pages, robots, include_trend=True):
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    topicmap, errors, observations = {}, [], {}
    completed = 0
    blocked_paths = set()
    limited = []
    official_trend=[]
    trend_error=None
    trend_observed_at=None
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(locale='ja-JP', viewport={'width':1280,'height':900},
                                      service_workers='block')
        def guard(route):
            u=urlsplit(route.request.url)
            if u.hostname=='note.com' and not robots.can_fetch(UA, route.request.url):
                blocked_paths.add(u.path.split('/')[1])
                route.abort()
            elif route.request.resource_type in ('image','media','font'):
                route.abort()
            else:
                route.continue_()
        context.route('**/*',guard)
        page=context.new_page()
        def response(r):
            if urlsplit(r.url).hostname=='note.com' and r.status in (403,429,503) and r.request.resource_type in ('document','xhr','fetch'):
                limited.append(r.status)
        page.on('response',response)
        try:
            for p in pages:
                if limited: break
                blocked_paths.clear()
                time.sleep(2)
                try:
                    if not robots.can_fetch(UA,p['url']): raise RuntimeError('robots.txt disallows URL')
                    res=page.goto(p['url'],wait_until='domcontentloaded',timeout=18000)
                    if res is None or res.status!=200: raise RuntimeError(f'HTTP {res.status if res else "unknown"}')
                    try:
                        selector='h2 a[href*="/tag/"], h3 a[href*="/tag/"], h2 a[href*="/interests/"], h2 a[href*="/hashtag/"]'
                        if urlsplit(p['url']).path in ('/topic/keiba','/topic/keirin'):
                            selector+=', #main-content a[href*="/tag/"][aria-label], #main-content a[href*="/hashtag/"][aria-label]'
                        page.locator(selector).first.wait_for(timeout=8000)
                    except PWTimeout:
                        pass
                    ordered=ordered_topics(page.content(),p['url'])
                    found=set(ordered)
                    # Scroll the public page only; stop once stable or after a bounded number of steps.
                    stable=0
                    for _ in range(12 if found else 0):
                        if limited: break
                        page.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)')
                        page.wait_for_timeout(800)
                        new=[n for n in ordered_topics(page.content(),p['url']) if n not in found]
                        if new: ordered.extend(new); found.update(new); stable=0
                        else: stable+=1
                        if stable>=3: break
                    if limited: raise RuntimeError(f'access limited: HTTP {limited[-1]}')
                    print(f'BROWSER {p["category"]}: extracted={len(found)}, blocked groups={sorted(blocked_paths)}',flush=True)
                    if not found and p.get('topics'):
                        raise RuntimeError('No public heading links after rendering')
                    for n in found: topicmap.setdefault(n,set()).add(p['category'])
                    if found:
                        completed+=1
                        observations[p['category']]=ordered
                except Exception as e:
                    msg=f'{p["category"]}: {type(e).__name__}: {str(e)[:160]}'
                    errors.append(msg); print(f'WARNING {msg}',flush=True)
            if include_trend and not limited:
                try:
                    url=BASE+'/trend'
                    if not robots.can_fetch(UA,url): raise RuntimeError('robots.txt disallows URL')
                    time.sleep(2)
                    res=page.goto(url,wait_until='domcontentloaded',timeout=18000)
                    if res is None or res.status!=200: raise RuntimeError(f'HTTP {res.status if res else "unknown"}')
                    try: page.locator('#main-content section h2 a[href*="/tag/"]').first.wait_for(timeout=8000)
                    except PWTimeout: pass
                    if limited: raise RuntimeError(f'access limited: HTTP {limited[-1]}')
                    # Public rendered page: scroll progressively, accumulating explicit ranks.
                    seen={}
                    stable=0
                    for _ in range(24):
                        if limited: raise RuntimeError(f'access limited: HTTP {limited[-1]}')
                        names=parse_official_trend(page.content())
                        if not names: raise RuntimeError('Inconsistent or missing trend ranks')
                        if any(seen.get(i,n)!=n for i,n in enumerate(names,1)):
                            raise RuntimeError('Ranking changed during collection')
                        old=len(seen)
                        seen.update(enumerate(names,1))
                        bottom=page.evaluate('window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 8')
                        stable=stable+1 if bottom and len(seen)==old else 0
                        if stable>=3 and len(seen)>=19: break
                        page.evaluate('window.scrollBy(0, Math.max(window.innerHeight * 0.85, 500))')
                        page.wait_for_timeout(1200)
                    if limited: raise RuntimeError(f'access limited: HTTP {limited[-1]}')
                    if stable<3 or len(seen)<19: raise RuntimeError(f'Trend list incomplete: {len(seen)} ranks; bottom not stable or below observed 19')
                    official_trend=[seen[i] for i in range(1,len(seen)+1)]
                    trend_observed_at=datetime.now(JST).isoformat(timespec='seconds')
                    print(f'Official trend: {len(official_trend)} ranked topics',flush=True)
                except Exception as e:
                    official_trend=[]
                    trend_error=f'急上昇: {type(e).__name__}: {str(e)[:160]}'
                    print(f'WARNING {trend_error}',flush=True)
            elif include_trend:
                trend_error='急上昇: アクセス制限により未取得'
        finally:
            browser.close()
    if limited: errors.append(f'Access limited: HTTP {limited[-1]}; stopped remaining categories')
    return topicmap,errors,completed,observations,official_trend,trend_error,trend_observed_at

def collect():
    if PENDING.exists(): raise RuntimeError('Unsent notification exists; run notify first')
    seed=read(SEED)
    state=read(STATE) if STATE.exists() else init(seed)
    session=requests.Session()
    session.headers['User-Agent']=UA
    r=session.get(BASE+'/robots.txt',timeout=20,allow_redirects=False)
    if r.status_code!=200: raise RuntimeError('robots.txt unavailable')
    robots=RobotFileParser(); robots.parse(r.content.decode('utf-8-sig', errors='strict').splitlines())
    def get(url):
        if not robots.can_fetch(UA,url): raise RuntimeError('robots.txt disallows URL')
        time.sleep(2)
        r=session.get(url,timeout=20,allow_redirects=False)
        if r.status_code in (403,429,503): raise SystemExit(f'HTTP {r.status_code} {urlsplit(url).path}: access limited; stop crawl')
        if r.status_code!=200: raise RuntimeError(f'HTTP {r.status_code} {urlsplit(url).path}')
        print(f'GET {urlsplit(url).path}: HTTP {r.status_code}, bytes={len(r.content)}, type={r.headers.get("Content-Type", "unknown")}, encoding={r.encoding}', flush=True)
        # note pages are UTF-8; do not let requests default to ISO-8859-1.
        return r.content.decode('utf-8-sig', errors='strict')
    day=datetime.now(JST).date().isoformat()
    errors=[]
    try:
        contests=parse_contests(get(BASE+'/contests'))
        print(f'Contest headings: {len(contests)}', flush=True)
        if len(contests)<50: raise RuntimeError('Unexpectedly small contest list')
    except Exception as e:
        contests=None; errors.append(f'コンテスト: {type(e).__name__}: {e}')
        print(f'WARNING {errors[-1]}', flush=True)
    pages=seed['categories']+[{'category':'AI','url':seed['additional_topic_page']['url'],'topics':seed['additional_topic_page']['topics']}]
    try:
        topicmap,topic_errors,completed,observations,official_trend,trend_error,trend_observed_at=collect_topics_browser(pages,robots,include_trend=False)
        errors.extend(topic_errors)
    except Exception as e:
        topicmap={}; completed=0; observations={}; official_trend=[]; trend_error='急上昇: ブラウザ取得失敗'; trend_observed_at=None
        errors.append(f'Browser: {type(e).__name__}: {str(e)[:160]}')
        print(f'WARNING {errors[-1]}',flush=True)
    if contests is None and not topicmap and not official_trend:
        raise RuntimeError('Neither source extracted; preserve old state')
    if contests is not None:
        hist=state.setdefault('contest_history',{})
        previous=state.get('contest_snapshot_date')
        if previous and previous<day and previous not in hist:
            hist[previous]=sorted(n for n,t in state['tags'].items() if t['contest_current'])
        hist[day]=sorted(contests)
        cutoff=(datetime.fromisoformat(day)-timedelta(days=59)).date().isoformat()
        state['contest_history']={d:v for d,v in hist.items() if d>=cutoff}
    diff=merge(state,contests,topicmap,day)
    diff.update(errors=errors,topic_pages_ok=completed,topic_pages_total=len(pages),
                contest_ok=contests is not None,topic_ok=bool(topicmap) and not errors)
    latest=state.get('official_trend_history',{}).get(day,[])
    trend=dict(ranks=latest,previous_day=None,entered=[],left=[],new=[],observed_at=state.get('official_trend_times',{}).get(day)) if latest else None
    diff['official_trend_ok']=trend is not None
    diff['official_trend']=trend
    if trend:
        diff['new']=sorted(set(diff['new'])|set(trend['new']))
        diff['total']=len(state['tags'])
    if trend_error: diff['errors'].append(trend_error)
    state['last_collection']={k:diff[k] for k in ('day','topic_pages_ok','topic_pages_total','contest_ok','topic_ok','official_trend_ok','errors')}
    if observations:
        history=state.setdefault('topic_observations',{})
        history[day]={'pages':observations,'complete':diff['topic_ok'],'coverage':completed,'total':len(pages)}
        cutoff=(datetime.fromisoformat(day)-timedelta(days=59)).date().isoformat()
        state['topic_observations']={d:s for d,s in history.items() if d>=cutoff}
    change=next((x for x in daily_changes(state)['days'] if x['day']==day),{})
    comparison=change.get('topic')
    diff['topic_comparison']=comparison is not None
    if comparison:
        diff['topic_added']=comparison['added']
        diff['topic_removed']=comparison['removed']
        diff['topic_common_pages']=comparison['common_pages']
    ranking=report(state)
    if observations:
        state['topic_observations'][day]['scores']={r['tag']:r['trend_score'] for r in ranking['tags'] if r['trend_score'] is not None and r['categories']}
    diff['trend_top']=[r['tag'] for r in ranking['tags'] if r['categories'] and r['trend_score'] is not None][:5]
    diff['trend_ready']=ranking['comparison_ready']
    diff['rising']=[r['tag'] for r in sorted(ranking['tags'],key=lambda r:-(r['momentum'] or 0)) if r['kind']=='急上昇' and r['categories']][:5]
    save(STATE,state); save(PENDING,diff)
    print(f"Collected {diff['total']} tags; topic pages {completed}/{len(pages)}; {len(errors)} warnings",flush=True)

def verify():
    result=read(STATE).get('last_collection',{})
    if not result.get('contest_ok') or not result.get('topic_ok') :
        raise RuntimeError('Partial collection only; successful source saved and notified, inspect warnings')
    print('Both sources collected and notification workflow completed')

def message(d):
    def show(xs,limit=8):
        return '、'.join('#'+x[:60] for x in xs[:limit])+(f' ほか{len(xs)-limit}件' if len(xs)>limit else '') if xs else 'なし'
    site=os.environ.get('ROYAL_SITE_URL','').strip()
    if urlsplit(site).scheme!='https': site='https://royal-tag-maker.nero-prince.workers.dev/'
    trend=d.get('official_trend')
    if trend:
        ranks=(f"観測時刻: {trend['observed_at'][11:16]} JST\n" if trend.get('observed_at') else '')+'\n'.join(f'{i}位 #{n[:100]}' for i,n in enumerate(trend['ranks'],1))
        if trend['previous_day'] and trend.get('previous_complete',True):
            ranks+=f"\n新規ランクイン: {show(trend['entered'],5)} / 圏外: {show(trend['left'],5)}（前回 {trend['previous_day']} 比）"
        elif trend['previous_day']:
            ranks+='\n前回順位は取得不完全のため差分比較なし'
    else: ranks='本日の独立処理の観測結果なし'
    if d.get('topic_comparison'):
        topic_summary=f"新着 {len(d['topic_added'])}件 / 非掲載 {len(d['topic_removed'])}件（共通 {d['topic_common_pages']}カテゴリ）"
    else: topic_summary='比較可能な観測データなし' if 'topic_comparison' in d else show(d.get('topic_added',[]))
    return (f"🌙 ROYAL TAG MAKER｜{d['day']}\n"
            f"累計 {d['total']}種類 ／ 新規 +{len(d['new'])}種類\n"
            f"【note公式 急上昇（独立処理の最新観測）】\n{ranks}\n"
            f"🌙 全件差分: {site.rstrip('/')}/changes.html\n"
            f"【新規登録】{show(d['new'])}\n"
            f"【公式お題・コンテスト新規掲載】{show(d['contest_added'],5)}\n"
            f"【公式一覧から非掲載】{show(d['contest_removed'],5)}\n"
            f"【カテゴリ掲載の変化】{topic_summary}\n"
            f"【掲載注目候補】{show(d.get('trend_top',[]),5)}\n"
            f"【独自の上昇傾向】{show(d.get('rising',[]),5) if d.get('trend_ready') else '履歴蓄積中'}\n"
            f"公式一覧掲載タグは最大2個。記事に関連するタグだけ使ってね。\n"
            f"※コングラ獲得保証なし。取得警告 {len(d['errors'])}件。トピック取得 {d.get('topic_pages_ok','?')}/{d.get('topic_pages_total','?')}ページ。\n" + (f'🌙 専用サイト {site}' if site else ''))[:1900]

def notify():
    if not PENDING.exists(): return
    url=os.environ.get('DISCORD_WEBHOOK_URL','')
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname!='discord.com' or not u.path.startswith('/api/webhooks/'):
        raise RuntimeError('Configure DISCORD_WEBHOOK_URL as a repository secret')
    try:
        r=requests.post(url,params={'wait':'true'},json={'content':message(read(PENDING)),'allowed_mentions':{'parse':[]}},timeout=20,allow_redirects=False)
    except requests.RequestException:
        raise RuntimeError('Discord connection failed (URL redacted)') from None
    if r.status_code not in (200,204): raise RuntimeError(f'Discord HTTP {r.status_code}')
    PENDING.unlink()
    print('Discord notification sent')

if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ('collect','notify','verify'): sys.exit('Usage: collect.py collect|notify|verify')
    {'collect':collect,'notify':notify,'verify':verify}[sys.argv[1]]()
