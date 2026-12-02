import unittest
from collect import parse_topics,parse_contests,init,merge,read,SEED,message
class Test(unittest.TestCase):
    def test_topics(self):
        self.assertEqual(parse_topics('<h2><a href="/tag/AI">AI</a></h2><h3><a href="/tag/no">記事</a></h3>'),{'AI'})
    def test_topic_link_label_variants(self):
        html='<h2><a href="/tag/%E6%97%A5%E5%B8%B8"><span>日常</span><span>関連記事</span></a></h2><h2>冬支度</h2><a href="/tag/冬支度">もっとみる</a><h3><a href="/tag/無関係">記事タイトル</a></h3>'
        self.assertEqual(parse_topics(html),{'日常','冬支度'})
    def test_utf8_topic_markup(self):
        html='<h2><a href="/tag/%E5%A4%A7%E6%8E%83%E9%99%A4"><span aria-hidden="true"></span><span>大掃除</span><svg></svg></a></h2>'
        self.assertEqual(parse_topics(html.encode('utf-8').decode('utf-8-sig')),{'大掃除'})
    def test_interest_and_special_category_links(self):
        html='<h2><a href="/interests/やってみた">やってみた</a></h2><aside><a href="/tag/無関係">無関係</a></aside>'
        self.assertEqual(parse_topics(html),{'やってみた'})
        html='<main id="main-content"><a href="/hashtag/競輪選手?f=hot" aria-label="#競輪選手"></a></main><aside><a href="/hashtag/無関係" aria-label="無関係"></a></aside>'
        self.assertEqual(parse_topics(html,'https://note.com/topic/keirin'),{'競輪選手'})
        self.assertEqual(parse_topics(html),set())
        html='<main id="main-content"><a href="/tag/ジャパンカップ" aria-label="ジャパンカップ投票ページ"></a><a href="/tag/別記事" aria-label="記事紹介"></a></main>'
        self.assertEqual(parse_topics(html,'https://note.com/topic/keiba'),{'ジャパンカップ'})
    def test_unlinked_editorial_heading_not_a_tag(self):
        self.assertEqual(parse_topics('<main id="main-content"><h2>地方創生 記事</h2></main>','https://note.com/topic/local'),set())
    def test_contests(self):
        self.assertEqual(parse_contests('<h3>#今日やったこと</h3><h5>#自己紹介</h5>'),{'今日やったこと','自己紹介'})
    def test_partial_contest_preserves_topic_snapshot(self):
        s=init(read(SEED)); prior=s['topic_snapshot_date']
        merge(s,{'公式テスト'}, {}, '2026-12-03')
        self.assertEqual(s['topic_snapshot_date'],prior)
        self.assertTrue(s['tags']['公式テスト']['contest_current'])
    def test_category_alias_not_reintroduced(self):
        seed=read(SEED)
        seed['tags'].append({'name':'別名テスト','topic_categories':['AI','AI（追加ページ）'],'contest_list_member':False,'congrats_reported':False})
        s=init(seed)
        self.assertEqual(s['tags']['別名テスト']['topic_categories'],['AI'])
        merge(s,None,{'別名テスト':{'AI（追加ページ）','AI'}},'2026-12-03')
        self.assertEqual(s['tags']['別名テスト']['topic_categories'],['AI'])
    def test_merge(self):
        s=init(read(SEED)); prev=len(s['tags']); d=merge(s,{'テスト公式'},{'テスト新規':{'創作'}},'2026-12-03')
        self.assertEqual(d['total'],prev+2); self.assertTrue(s['tags']['テスト公式']['contest_current'])
        merge(s,None,{'テスト新規':{'創作'}},'2026-12-03')
        self.assertEqual(s['tags']['テスト新規']['topic_days'],['2026-12-03'])
        self.assertTrue(s['tags']['テスト公式']['contest_current'])
        self.assertIn('ROYAL TAG MAKER',message(dict(d,errors=[])))
if __name__=='__main__': unittest.main()
