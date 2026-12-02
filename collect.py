import json, os, time, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
from urllib.robotparser import RobotFileParser
import requests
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
    if u.hostname=='note.com' and u.path.startswith('/tag/'):
        n=unquote(u.path.removeprefix('/tag/')).strip('/')
        if n and '/' not in n: return normalize(n)

def parse_topics(html):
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
    return names

def parse_contests(html):
    soup=BeautifulSoup(html,'html.parser')
    return {n for h in soup.select('h3,h4,h5') if (s:=h.get_text(' ',strip=True)).startswith('#') and (n:=normalize(s))}

def init(seed):
    tags={}
    for t in seed['tags']:
        tags[t['name']]=dict(first_seen=seed['as_of'],last_seen=seed['as_of'],contest_ever=t['contest_list_member'],contest_current=t['contest_list_member'],congrats_reported=t['congrats_reported'],topic_categories=t['topic_categories'],topic_days=[seed['as_of']] if t['topic_categories'] else [],hashtag_usable_verified=t.get('hashtag_usable_verified'))
    return dict(tags=tags,contest_snapshot_date=seed['as_of'],topic_snapshot_date=seed['as_of'])

def merge(state,contests,topicmap,day):
    tags=state['tags']; old=set(tags)
    old_contests={n for n,t in tags.items() if t['contest_current']}
    old_topics={n for n,t in tags.items() if t['topic_days'] and t['topic_days'][-1]==state.get('topic_snapshot_date')}
    for n in set(topicmap)|(contests if contests is not None else set()):
        t=tags.setdefault(n,dict(first_seen=day,last_seen=day,contest_ever=False,contest_current=False,congrats_reported=False,topic_categories=[],topic_days=[],hashtag_usable_verified=None))
        t['last_seen']=day
        if n in topicmap:
            t['topic_categories']=sorted(set(t['topic_categories'])|topicmap[n])
            t['topic_days']=sorted(set(t['topic_days'])|{day})
    if contests is not None:
        for n,t in tags.items():
            t['contest_current']=n in contests
            t['contest_ever']=t['contest_ever'] or t['contest_current']
        state['contest_snapshot_date']=day
    state['topic_snapshot_date']=day
    return dict(day=day,total=len(tags),new=sorted(set(tags)-old),contest_added=sorted(contests-old_contests) if contests is not None else [],contest_removed=sorted(old_contests-contests) if contests is not None else [],topic_added=sorted(set(topicmap)-old_topics),topic_count=len(topicmap))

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
    topicmap={}
    pages=seed['categories']+[{'category':'AI','url':seed['additional_topic_page']['url']}]
    for p in pages:
        try:
            html=get(p['url'])
            found=parse_topics(html)
            soup=BeautifulSoup(html,'html.parser')
            print(f'CATEGORY {p["category"]}: headings={len(soup.select("h2"))}, tag_links={sum(1 for a in soup.select("a[href]") if taglink(a["href"]))}, extracted={len(found)}', flush=True)
            if not found and p.get('topics'): raise RuntimeError('No heading links found')
            for n in found: topicmap.setdefault(n,set()).add(p['category'])
        except Exception as e:
            errors.append(f"{p['category']}: {type(e).__name__}: {e}")
            print(f'WARNING {errors[-1]}', flush=True)
    if not topicmap:
        raise RuntimeError(f'No topic data extracted; preserve old state. Warnings: {len(errors)}; contest headings: {len(contests) if contests is not None else "unavailable"}. See GET and CATEGORY logs above.')
    diff=merge(state,contests,topicmap,day)
    diff['errors']=errors
    save(STATE,state); save(PENDING,diff)
    print(f"Collected {diff['total']} tags; {len(errors)} warnings")

def message(d):
    def show(xs,limit=8):
        return '、'.join('#'+x[:60] for x in xs[:limit])+(f' ほか{len(xs)-limit}件' if len(xs)>limit else '') if xs else 'なし'
    return (f"🌙 ROYAL TAG MAKER｜{d['day']}\n"
            f"累計 {d['total']}種類 ／ 新規 +{len(d['new'])}種類\n"
            f"【新規登録】{show(d['new'])}\n"
            f"【公式お題・コンテスト新規掲載】{show(d['contest_added'],5)}\n"
            f"【公式一覧から非掲載】{show(d['contest_removed'],5)}\n"
            f"【新着トピック】{show(d['topic_added'])}\n"
            f"公式一覧掲載タグは最大2個。記事に関連するタグだけ使ってね。\n"
            f"※コングラ獲得保証なし。取得警告 {len(d['errors'])}件／初期HTMLのみ。")[:1900]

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
    if len(sys.argv)!=2 or sys.argv[1] not in ('collect','notify'): sys.exit('Usage: collect.py collect|notify')
    {'collect':collect,'notify':notify}[sys.argv[1]]()
