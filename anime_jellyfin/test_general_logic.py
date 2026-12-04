import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import organize_anime as o

class GeneralLogicTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.root=self.base/'Anime';self.root.mkdir()
        self.movies=self.base/'Movies';self.movies.mkdir()
    def video(self,name):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'video');return p
    def plan(self):return o.make_plan(self.root,movies_root=self.movies)
    def test_new_anime_preview_move_undo_and_idempotence(self):
        src=self.video('[Fansub] Completely New Series - 03 [1080p].mkv')
        sub=self.video('[Fansub] Completely New Series - 03 [1080p].pt-BR.ass')
        plan=self.plan();self.assertEqual(len(plan['entries']),2)
        self.assertFalse((self.root/'Completely New Series').exists())
        journal=self.base/'move.jsonl'
        with patch.object(o,'exclusive_copy',side_effect=AssertionError('no copy')),contextlib.redirect_stdout(io.StringIO()):
            o.apply(plan,journal)
            self.assertFalse(src.exists());self.assertFalse(sub.exists())
            self.assertEqual(self.plan()['entries'],[])
            o.undo(journal)
        self.assertTrue(src.exists());self.assertTrue(sub.exists())
    def test_episode_nfo_moves_renames_and_undo_preserves_shared_metadata(self):
        src=self.video('[G] New Show - 01 [1080p].mkv')
        nfo=self.video('[G] New Show - 01 [1080p].nfo')
        shared=self.video('tvshow.nfo'); unrelated=self.video('other.nfo')
        original_nfo=nfo.read_bytes()
        plan=self.plan();self.assertEqual(len(plan['entries']),2)
        video_dest=Path(next(e['destination'] for e in plan['entries'] if e['kind']=='video'))
        nfo_dest=video_dest.with_suffix('.nfo')
        journal=self.base/'nfo.jsonl'
        with contextlib.redirect_stdout(io.StringIO()):
            o.apply(plan,journal)
            self.assertEqual(nfo_dest.read_bytes(),original_nfo)
            self.assertFalse(nfo.exists());self.assertTrue(shared.exists());self.assertTrue(unrelated.exists())
            o.undo(journal)
        self.assertTrue(nfo.exists());self.assertTrue(src.exists())

    def test_exact_episode_alias_reuses_folder(self):
        self.video('Existing Name/Release Title - S01E01 - 1080p [aaaaaaaaaa].mkv')
        self.video('[G] Release Title Season 2 - 03 [1080p].mkv')
        plan=self.plan();self.assertEqual(len(plan['entries']),1)
        self.assertEqual(Path(plan['entries'][0]['destination']).parent,self.root/'Existing Name')
    def test_ambiguous_folder_does_not_guess(self):
        for name in ('One','Two'):self.video(name+'/Title - S01E01 - 1080p [aaaaaaaaaa].mkv')
        loose=self.video('[G] Title - 02.mkv');p=self.plan()
        self.assertTrue(any(r['source']==loose.name and 'Multiple' in r['reason'] for r in p['review']))
    def test_more_filename_patterns(self):
        for name,expected in [('A New Show 1x03 [1080p].mkv',('A New Show',1,3)),('[G] New Show Episode 03 [1080p].mkv',('New Show',1,3)),('[G] New Show 03 (1080p).mkv',('New Show',1,3)),('[G] New_Show_-_03_[1080p].mkv',('New Show',1,3))]:
            with self.subTest(name=name):self.assertEqual(o.parse_name(self.root/name,self.root)[:3],expected)
    def test_uncertain_files_reported_and_untouched(self):
        files=[self.video(n) for n in ('Unknown.mkv','[G] Series - 61.mkv','[G] Series OVA - 01.mkv','Series - 12.5.mkv')]
        with contextlib.redirect_stdout(io.StringIO()):
            o.main(['plan','--source',str(self.root),'--movies',str(self.movies),'--output',str(self.base/'logs'/'plan.json')])
        report=(self.base/'logs'/'PENDENCIAS_ORGANIZACAO.txt').read_text(encoding='utf-8-sig')
        for p in files:self.assertIn(p.name,report);self.assertTrue(p.exists())
    def test_forged_new_folder_is_rejected(self):
        self.video('[G] New Series - 01.mkv');p=self.plan()
        p['create_directories'].append(str(self.base/'Outside'))
        with self.assertRaises(ValueError):o.apply(p,self.base/'j.jsonl')
        self.assertFalse((self.base/'Outside').exists())
    def test_numbered_sequel_not_guessed(self):
        for n in ('Series 2 - 01.mkv','Series - Arc-hen - 03.mkv','Series Episode 12.5.mkv'):
            with self.subTest(n=n),self.assertRaises(ValueError):o.parse_name(self.root/n,self.root)

if __name__=='__main__':unittest.main()
