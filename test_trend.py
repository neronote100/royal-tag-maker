import unittest
from datetime import date,timedelta
from build_site import report,canonical_categories,genre_names,normalize_snapshot
from collect import ordered_topics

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
    def test_observation_order(self):
        html='<main id="main-content"><h2><a href="/tag/冬">冬</a></h2><h2><a href="/tag/AI">AI</a></h2><h2><a href="/tag/冬">冬</a></h2></main>'
        self.assertEqual(ordered_topics(html),['冬','AI'])
if __name__=='__main__': unittest.main()
