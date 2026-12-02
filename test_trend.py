import unittest
from datetime import date,timedelta
from build_site import report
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
    def test_observation_order(self):
        html='<main id="main-content"><h2><a href="/tag/冬">冬</a></h2><h2><a href="/tag/AI">AI</a></h2><h2><a href="/tag/冬">冬</a></h2></main>'
        self.assertEqual(ordered_topics(html),['冬','AI'])
if __name__=='__main__': unittest.main()
