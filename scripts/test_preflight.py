import unittest
from pathlib import Path
from check import limits
from dry_run import inspect

class Rehearsal(unittest.TestCase):
    def test_limits(self):
        self.assertTrue(limits(48000,1536000,199999999,True)['passed'])
        self.assertFalse(limits(48000,1536000,200000000,True)['passed'])
        for hz,rate in [(44100,1536000),(48000,320000),(48000,None)]:
            self.assertIsNone(limits(hz,rate,42,True)['passed'])

    def test_other_route(self):
        r=inspect(dict(route='数字专辑',album={},tracks=[]),Path.cwd())
        self.assertTrue(r['blockers'])
        self.assertFalse(r['external_actions'])

    def test_existing(self):
        for source in ['draft','tianyin']:
            r=inspect(dict(route='普通专辑',album={'mode':'existing','id':'x','name':'x'},
                           tracks=[dict(source=source,ai_usage=True,publish_mode='定时')]),Path.cwd())
            self.assertFalse(r['blockers'])
            self.assertFalse(r['files'])
            for k in ['ai_tools','timezone','source_ref']:
                self.assertIn(k,str(r['verify']))
            self.assertFalse(r['authorized'])

    def test_lengths(self):
        for n in [9,10,2000,2001]:
            a=dict(mode='new',description='字'*n,name='名'*51)
            r=inspect(dict(route='普通专辑',album=a,tracks=[]),Path.cwd())
            self.assertIn('album.name',str(r['blockers']))
            self.assertEqual('album.description' in str(r['blockers']),n in [9,2001])

    def draft(self, **kw):
        return dict(route='普通专辑',album={'mode':'existing','id':'x','name':'x'},
                    promotion={},tracks=[dict(source='draft',source_ref='song-1',**kw)])

    def test_defaults_are_not_evidence(self):
        d=self.draft(song_type='原创',version='录音室',artist='账号歌手',is_singer=True,ai_usage=False)
        r=inspect(d,Path.cwd())
        facts=next(v for v in r['verify'] if '事实依据' in v)
        for field in ('artist','is_singer','song_type','version','ai_usage'):
            self.assertIn(field,facts)
        self.assertIn('original_basis',str(r['verify']))
        self.assertFalse(r['authorized'])

    def test_tool_branch(self):
        r=inspect(self.draft(ai_usage=True,ai_option='其他'),Path.cwd())
        for field in ('ai_tools','ai_rights','ai_requirements','后续未验证','composer'):
            self.assertIn(field,str(r['verify']))
        self.assertTrue(inspect(self.draft(ai_usage=False,ai_tools=['示例']),Path.cwd())['blockers'])

    def test_save_does_not_imply_restore(self):
        d=self.draft(readback=dict(before={'ai_usage':True,'ai_option':None},
                     after={'ai_usage':False},saved_ref='1',reloaded_ref='1',full_check=True))
        r=inspect(d,Path.cwd())
        self.assertEqual(len(r['readback']),3)
        self.assertEqual(r['readback'][2]['differences'],['ai_option','ai_usage'])
        self.assertIn('专辑资料',str(r['verify']))
        self.assertIn('宣传内容',str(r['verify']))
        self.assertTrue(r['blockers'])
        self.assertEqual(r['external_actions'],[])

    def test_existing_ref_and_conflict(self):
        d=self.draft(ai_usage=True,readback={'loaded':{'ai_usage':False}})
        d['tracks'].append(dict(source='draft',source_ref='song-1'))
        r=inspect(d,Path.cwd())
        self.assertIn('重复来源',str(r['blockers']))
        self.assertIn('ai_usage',str(r['blockers']))
        self.assertFalse(r['files'])

    def test_different_snapshots(self):
        d=self.draft()
        d['save_observed']=True
        for i,obj in enumerate([d['album'],d['promotion'],*d['tracks']]):
            obj['readback']=dict(before={'x':False},after={'x':False},saved_ref=str(i),
                                 reloaded_ref=str(i),full_check=True)
        d['album']['readback']['reloaded_ref']='wrong'
        d['promotion']['readback']['full_check']=False
        r=inspect(d,Path.cwd())
        self.assertEqual(r['readback'][0]['status'],'对象不同')
        self.assertEqual(r['readback'][1]['status'],'回读未完整验证')
        self.assertIn('前后值相同',r['readback'][2]['status'])
        self.assertFalse(r['authorized'])

if __name__=='__main__':
    unittest.main()
