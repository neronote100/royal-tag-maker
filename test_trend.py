import unittest
from datetime import date,timedelta
from build_site import report,canonical_categories,genre_names,normalize_snapshot,daily_changes,trend_records,advance_trend_records
from collect import ordered_topics,parse_official_trend,merge_official_trend,message
from trend import record

class TrendTests(unittest.TestCase):
    def state(self):
        day='2026-12-14'
        return {'topic_snapshot_date':day,'last_collection':{'day':day},'tags':{'AI':{'topic_days':[day],'topic_categories':['創作'],'contest_current':False,'contest_ever':True,'congrats_reported':True,'last_seen':day,'first_seen':day},'冬':{'topic_days':[],'topic_categories':[],'contest_current':True,'contest_ever':True,'congrats_reported':False,'last_seen':day,'first_seen':day}}}
    def test_no_fake_momentum(self):
        r=report(self.state())
        self.assertTrue(r['legacy'])
        self.assertFalse(r['comparison_ready'])
        self.assertTrue(all(t['momentum'] is None for t in r['tags']))
        self.assertEqual(next(t for t in r['tags'] if t['tag']=='AI')['contest'],'previously_listed')
    def test_comparable_days(self):
        s=self.state()
        s['topic_observations']={}
        for i in range(14):
            d=(date.fromisoformat(s['topic_snapshot_date'])-timedelta(days=i)).isoformat()
            s['topic_observations'][d]={'complete':True,'pages':{'創作':['AI'] if i<7 else ['冬']}}
        s['topic_observations']['2026-12-13']['complete']=False
        r=report(s)
        ai=next(t for t in r['tags'] if t['tag']=='AI')
        self.assertTrue(r['comparison_ready'])
        self.assertEqual(r['recent_days'],6)
        self.assertEqual(ai['momentum'],100)
        self.assertEqual(ai['kind'],'急上昇')
        self.assertEqual(ai['position_score'],100)
        self.assertEqual(ai['score_weight'],100)
    def test_alias_and_genre_breadth(self):
        s=self.state()
        cats=['AI','AI（追加ページ）','AI・機械学習','DIY','コンピュータ・IT','デザイン','ビジネス','プログラミング','科学・テクノロジー']
        s['tags']['AI']['topic_categories']=cats
        r=next(t for t in report(s)['tags'] if t['tag']=='AI')
        self.assertEqual(r['category_count'],8)
        self.assertEqual(r['genre_count'],3)
        self.assertIsNone(r['observed_page_count'])
        self.assertEqual(len(r['raw_categories']),9)
        self.assertEqual(r['genres'],['ビジネス・経済','創作・アート','科学・IT'])
        self.assertEqual(normalize_snapshot({'pages':{'AI':['a','b'],'AI（追加ページ）':['b','c']}})['pages'],{'AI':['a','b','c']})
        day=s['topic_snapshot_date']
        s['topic_observations']={day:{'complete':True,'pages':{'AI':['AI'],'AI（追加ページ）':['AI'],'DIY':['AI']}}}
        r=next(t for t in report(s)['tags'] if t['tag']=='AI')
        self.assertEqual(r['observed_page_count'],2)
        self.assertEqual(r['genre_count'],2)
    def test_official_trend_rank_and_history(self):
        html='<main id="main-content"><h1>急上昇</h1><section><h2><a href="/tag/AWS%20Quick"><span class="sr-only">1位</span>AWS Quick</a></h2></section><section><h2><a href="/tag/冬"><span class="sr-only">2位</span>冬</a></h2></section></main><aside><h2><a href="/tag/無関係"><span class="sr-only">3位</span></a></h2></aside>'
        names=parse_official_trend(html)
        self.assertEqual(names,['AWS Quick','冬'])
        self.assertEqual(parse_official_trend(html.replace('2位','4位')),[])
        self.assertEqual(parse_official_trend('<h2><a href="/tag/冬">冬</a></h2>'),[])
        s=self.state()
        day=s['topic_snapshot_date']
        merge_official_trend(s,['AI','旧タグ'],'2026-12-13')
        delta=merge_official_trend(s,names,day)
        self.assertEqual(delta['entered'],names)
        self.assertEqual(delta['left'],['AI','旧タグ'])
        self.assertEqual(s['tags']['AWS Quick']['topic_categories'],[])
        s['last_collection']['official_trend_ok']=True
        rows={r['tag']:r for r in report(s)['tags']}
        self.assertEqual(rows['AWS Quick']['trend_score'],100)
        self.assertEqual(rows['冬']['trend_score'],95)
        self.assertEqual(rows['冬']['official_trend_rank'],2)
        self.assertEqual(rows['AWS Quick']['score_weight'],0)
        s['last_collection']['official_trend_ok']=False
        rows={r['tag']:r for r in report(s)['tags']}
        self.assertIsNone(rows['AWS Quick']['trend_score'])
        self.assertIsNone(rows['AWS Quick']['official_trend_rank'])
        self.assertIsNone(merge_official_trend(s,[],day))
        self.assertEqual(s['official_trend_history'][day],names)
        d=dict(day=day,total=4,new=[],contest_added=[],contest_removed=[],topic_added=[],errors=[],official_trend=delta)
        self.assertIn('1位 #AWS Quick\n2位 #冬',message(d))
    def test_trend_nav_recovers_fifth(self):
        names=['a','b','c','d','e']
        main='<main id="main-content"><h1>急上昇</h1>'+''.join(f'<section><h2><a href="/tag/{n}"><span class="sr-only">{i}位</span>{n}</a></h2></section>' for i,n in enumerate(names[:4],1))+'</main>'
        nav='<nav><a href="/trend">急上昇</a><ol>'+''.join(f'<li><a href="/tag/{n}"><span>{i}</span><span>{n}</span></a></li>' for i,n in enumerate(names,1))+'</ol></nav>'
        self.assertEqual(parse_official_trend(main+nav),names)
        self.assertEqual(parse_official_trend(main+nav.replace('/tag/a','/tag/z')),[])
    def test_full_trend_and_intraday_history(self):
        names=[f'tag{i}' for i in range(1,21)]
        html='<main id="main-content"><h1>急上昇</h1>'+''.join(f'<section><h2><a href="/tag/{n}"><span class="sr-only">{i}位</span>{n}</a></h2></section>' for i,n in enumerate(names,1))+'</main>'
        nav='<nav><a href="/trend">急上昇</a><ol>'+''.join(f'<li><a href="/tag/{n}"><span>{i}</span></a></li>' for i,n in enumerate(names[:5],1))+'</ol></nav>'
        self.assertEqual(parse_official_trend(html+nav),names)
        s=self.state()
        first=record(s,names,'2026-12-14T06:25:00+09:00')
        self.assertTrue(first['changed'])
        self.assertEqual(len(first['new']),20)
        same=record(s,names,'2026-12-14T09:25:00+09:00')
        self.assertFalse(same['changed'])
        newer=names[1:]+['new']
        diff=record(s,newer,'2026-12-14T12:25:00+09:00')
        self.assertEqual(diff['entered'],['new'])
        self.assertEqual(diff['left'],['tag1'])
        self.assertEqual(len(s['official_trend_samples']),3)
        self.assertEqual(len(daily_changes(s)['days'][0]['trend_samples']),3)
        r=next(t for t in report(s)['tags'] if t['tag']=='new')
        self.assertEqual(r['official_trend_rank'],20)
        self.assertEqual(r['trend_score'],50)
        with self.assertRaises(ValueError): record(s,names[:5],'2026-12-14T15:25:00+09:00')
    def test_championship_records_and_archive(self):
        s=self.state()
        names=['AI']+[f'tag{i}' for i in range(19)]
        other=['other']+names[1:]
        record(s,names,'2026-12-14T06:28:00+09:00')
        r=record(s,names,'2026-12-14T09:28:00+09:00')['records']['AI']
        self.assertEqual((r['streak'],r['appearances']), (2,1))
        r=record(s,names,'2026-12-14T09:45:00+09:00')['records']['AI']
        self.assertEqual(r['streak'],2)
        r=record(s,names,'2026-12-14T15:28:00+09:00')['records']['AI']
        self.assertEqual((r['streak'],r['appearances']), (1,1))
        self.assertIn('観測欠落',r['label'])
        record(s,other,'2026-12-14T18:28:00+09:00')
        r=record(s,names,'2026-12-14T21:28:00+09:00')['records']['AI']
        self.assertEqual(r['label'],'同日再登場・通算2度目')
        record(s,other,'2026-12-15T00:28:00+09:00')
        r=record(s,names,'2026-12-19T06:28:00+09:00')['records']['AI']
        self.assertEqual(r['label'],'5日ぶり・通算3度目')
        self.assertEqual(r['best_streak'],2)
        self.assertEqual(r['best_rank'],1)
        r=record(s,names,'2027-03-01T06:28:00+09:00')['records']['AI']
        self.assertEqual(r['appearances'],3)
        self.assertEqual(r['observations'],7)
        self.assertEqual(len(s['official_trend_samples']),1)
        ledger,timeline=trend_records(s)
        self.assertEqual(ledger['tracking_since'],'2026-12-14T06:28:00+09:00')
        self.assertEqual(ledger['records']['AI']['appearances'],3)
        self.assertEqual(daily_changes(s)['trend_records']['AI']['appearances'],3)
        self.assertEqual(advance_trend_records({},'2026-12-04T06:28:00+09:00',['partial']),{})
    def test_daily_changes_common_pages_only(self):
        s=self.state()
        s['topic_observations']={'2026-12-13':{'complete':True,'pages':{'AI':['a','b'],'missing':['c']}},'2026-12-14':{'complete':True,'pages':{'AI':['b','d'],'newpage':['e']}}}
        r=daily_changes(s)['days'][0]
        self.assertEqual(r['topic']['added'],['d'])
        self.assertEqual(r['topic']['removed'],['a'])
        self.assertEqual(r['topic']['common_pages'],1)
        self.assertEqual(r['topic']['excluded_pages'],['missing','newpage'])
        s['topic_observations']['2026-12-14']['complete']=False
        self.assertIsNone(daily_changes(s)['days'][0]['topic'])
    def test_evergreen_is_separate_from_trend(self):
        s=self.state()
        s['tags']['冬']['count_evidence']={'count':10000,'source_url':'https://note.com/hashtag/test','index_age':'historical','checked_on':'2026-12-03'}
        s['tags']['冬']['interest_url']='https://note.com/interests/冬'
        s['topic_observations']={s['topic_snapshot_date']:{'complete':True,'pages':{'創作':['AI']}}}
        r=report(s)
        winter=next(t for t in r['tags'] if t['tag']=='冬')
        self.assertTrue(winter['evergreen'])
        self.assertEqual(winter['post_count'],10000)
        self.assertIsNone(winter['trend_score'])
        self.assertEqual(winter['category_count'],0)
        self.assertEqual(r['evergreen_count'],1)
        s['tags']['冬']['count_evidence']['count']=9999
        self.assertFalse(next(t for t in report(s)['tags'] if t['tag']=='冬')['evergreen'])
    def test_observation_order(self):
        html='<main id="main-content"><h2><a href="/tag/冬">冬</a></h2><h2><a href="/tag/AI">AI</a></h2><h2><a href="/tag/冬">冬</a></h2></main>'
        self.assertEqual(ordered_topics(html),['冬','AI'])
if __name__=='__main__': unittest.main()
