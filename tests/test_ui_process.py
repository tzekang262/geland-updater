"""Process-isolated native redraw test: a Tk C-level hang must fail, not hang CI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

@unittest.skipUnless(os.name=='nt','Windows native redraw test')
class NativeRedrawTests(unittest.TestCase):
    def test_every_management_page_and_hover_state_returns(self):
        code=r'''
import json
from unittest.mock import patch
from tkinter import ttk
from test_system import Fixture
from geland.client import Client
from geland.desktop import App
f=Fixture();f.setUp()
with patch('geland.desktop.Client',side_effect=lambda config:Client({})):app=App()
app.cat=f.cat;app.render_releases();app.logged_in({'uid':'A','admin':True,'grant':{}})
app.tabs.select(app.author_tab);app.toggle_author_management()
visited=[]
for repeat in range(2):
 for index in range(len(app.author_inner.tabs())):
  app.author_inner.select(index);app.update()
  for x in range(10,app.author_inner.winfo_width(),45):
   app.author_inner.event_generate('<Motion>',x=x,y=12);app.update()
  visited.append(index)
style=ttk.Style(app)
assert str(style.lookup('TNotebook.Tab','padding',('selected',)))==str(style.lookup('TNotebook.Tab','padding',('!selected',)))
app.destroy();f.tearDown()
print(json.dumps({'visited':visited}))
'''
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as home:
            env={**os.environ,'GELAND_CLIENT_HOME':home,'PYTHONPATH':os.pathsep.join([str(root),str(root/'tests')])}
            result=subprocess.run([sys.executable,'-X','utf8','-c',code],cwd=root,env=env,capture_output=True,text=True,encoding='utf-8',timeout=40)
        self.assertEqual(result.returncode,0,result.stderr[-2500:])
        report=json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(report['visited'],[0,1,2,3,4]*2)
