"""Native resize responsiveness, including a populated release browser."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

@unittest.skipUnless(os.name=='nt','Windows native resize')
class ResizeTests(unittest.TestCase):
    def test_resize_burst_keeps_latest_size_and_cancels_destroyed_widgets(self):
        import tkinter as tk
        from geland.layout import LayoutTask
        root=tk.Tk();root.withdraw();self.addCleanup(root.destroy)
        errors=[];root.report_callback_exception=lambda *args:errors.append(str(args[1]))
        frame=tk.Frame(root);seen=[];task=LayoutTask(frame,lambda width:seen.append(width))
        for width in range(100):task.schedule(width)
        root.after(80,root.quit);root.mainloop()
        self.assertEqual(seen,[99])
        task.schedule(200);frame.destroy()
        root.after(80,root.quit);root.mainloop()
        self.assertEqual(seen,[99]);self.assertEqual(errors,[])

    def test_fifty_cards_resize_without_native_redraw_stall(self):
        code=r'''
import copy,json,time
from unittest.mock import patch
from test_system import Fixture
from geland.client import Client
from geland.desktop import App
f=Fixture();f.setUp()
with patch('geland.desktop.Client',side_effect=lambda config:Client({})):app=App()
errors=[];app.report_callback_exception=lambda *args:errors.append(str(args[1]))
app.cat=f.cat;sample=app.cat['releases'][0]
app.cat['releases']=[{**copy.deepcopy(sample),'id':f'resize-{i}'} for i in range(50)]
app.render_releases();app.update()
start=time.perf_counter()
for i in range(60):
 app.geometry(f'{790+(i%30)*17}x{620+i%10*8}');app.update()
app.after(120,app.quit);app.mainloop();app.update()
report={'seconds':time.perf_counter()-start,'errors':errors,'cards':len(app.release_cards.cards)}
app.destroy();f.tearDown();print(json.dumps(report))
'''
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as home:
            env={**os.environ,'GELAND_CLIENT_HOME':home,'PYTHONPATH':os.pathsep.join([str(root),str(root/'tests')])}
            result=subprocess.run([sys.executable,'-B','-X','utf8','-c',code],cwd=root,env=env,capture_output=True,text=True,encoding='utf-8',timeout=45)
        self.assertEqual(result.returncode,0,result.stderr[-2500:])
        report=json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(report['errors'],[]);self.assertEqual(report['cards'],50)
        self.assertLess(report['seconds'],30,report)
