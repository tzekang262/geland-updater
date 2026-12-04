"""Isolated native preview and hit-target acceptance. No production login or writes."""
import os,sys,json,tempfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_system import Fixture
from geland.client import Client
from geland.desktop import App
from geland import __version__
from PIL import ImageGrab

def main():
 f=Fixture();f.setUp()
 with tempfile.TemporaryDirectory() as home,patch.dict(os.environ,{'GELAND_CLIENT_HOME':home}):
  with patch('geland.desktop.Client',side_effect=lambda config:Client({})):app=App()
  app.enable_file_drop=lambda:None;app.geometry('1060x820')
  app.cat=f.cat;app.cat['releases']=app.cat['releases'][:1]
  app.cat['releases'][0].update(id='20261204GEland1',notes='新增物品翻譯，調整既有用詞。',author='GEland',published_at=1796366412)
  app.cat['manager_update']={'version':'0.5.8'}
  app.render_releases();app.render_update_notice();app.update()
  card=app.release_cards.cards[0];canvas=app.scroll_pages[0][1]
  card.toggle_files();app.update();canvas.yview_moveto(1);app.update()
  app.after(80,app.quit);app.mainloop();app.update()
  ImageGrab.grab(bbox=(app.winfo_rootx(),app.winfo_rooty(),app.winfo_rootx()+app.winfo_width(),app.winfo_rooty()+app.winfo_height())).save(ROOT/'docs/update-controls-preview.png')
  report={'actual_version':__version__,'fixture_update_version':'0.5.8','live_backend_contacted':False,
    'files_notes_target_px':[card.files_toggle.winfo_width(),card.files_toggle.winfo_height()],
    'update_target_px':[app.update_notice.winfo_width(),app.update_notice.winfo_height()],
    'font':str(__import__('tkinter').ttk.Style(app).lookup('CardAction.TButton','font'))}
  assert 34<=report['files_notes_target_px'][1]<=54
  assert report['update_target_px'][1]>=36
  (ROOT/'docs/update-controls-layout.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
  app.destroy()
 f.tearDown();print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
