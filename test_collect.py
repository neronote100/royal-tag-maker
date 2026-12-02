import unittest
from collect import parse_topics,parse_contests,init,merge,read,SEED,message
class Test(unittest.TestCase):
    def test_topics(self):
        self.assertEqual(parse_topics('<h2><a href="/tag/AI">AI</a></h2><h3><a href="/tag/no">記事</a></h3>'),{'AI'})
    def test_contests(self):
        self.assertEqual(parse_contests('<h3>#今日やったこと</h3><h5>#自己紹介</h5>'),{'今日やったこと','自己紹介'})
    def test_merge(self):
        s=init(read(SEED)); prev=len(s['tags']); d=merge(s,{'テスト公式'},{'テスト新規':{'創作'}},'2026-12-03')
        self.assertEqual(d['total'],prev+2); self.assertTrue(s['tags']['テスト公式']['contest_current'])
        merge(s,None,{'テスト新規':{'創作'}},'2026-12-03')
        self.assertEqual(s['tags']['テスト新規']['topic_days'],['2026-12-03'])
        self.assertTrue(s['tags']['テスト公式']['contest_current'])
        self.assertIn('ROYAL TAG MAKER',message(dict(d,errors=[])))
if __name__=='__main__': unittest.main()
