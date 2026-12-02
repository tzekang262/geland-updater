"""Build and exercise isolated Windows update EXEs. Never uses production trust."""
import os,sys,json,time,base64,shutil,subprocess,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from geland.core import canonical,file_hash
if os.name != 'nt': raise SystemExit('Windows only')
project=Path(__file__).resolve().parents[1]
r=project/'runtime'/'selfupdate-e2e'/uuid.uuid4().hex
r.mkdir(parents=True)
key=Ed25519PrivateKey.generate()
config={'api':'https://test.invalid','public_key':base64.b64encode(key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode(),'download_hosts':['test.invalid']}
(r/'client-config.json').write_text(json.dumps(config),'utf-8')
(r/"helper_entry.py").write_text('import sys,os,json\nfrom pathlib import Path\nimport os\nimport geland\ngeland.__version__="0.2.0"\nfrom geland.desktop import main\nif len(sys.argv)==2 and sys.argv[1]==\'--trigger\':\n from geland.client import Client\n from geland.core import read_json\n import geland.updater as u\n root=Path(os.environ[\'GELAND_E2E_ROOT\'])\n client=Client(read_json(Path(sys._MEIPASS)/\'client-config.json\'))\n client.request=lambda path:read_json(root/\'envelope.json\')\n u.download=lambda *args:(root/\'candidate.exe\').read_bytes()\n plan=u.stage(client,sys.executable,os.getpid())\n u.launch_helper(plan)\nelif len(sys.argv)==1:\n Path(os.environ[\'GELAND_CLIENT_HOME\'],\'old-restarted.txt\').write_text(\'original restarted\')\nelse: main()\n',"utf-8")
(r/"candidate_entry.py").write_text("import sys,json\nfrom pathlib import Path\nimport os\nimport geland\ngeland.__version__='0.3.0'\nfrom geland.desktop import App, main\nfrom geland.updater import acknowledge\nif len(sys.argv)==3 and sys.argv[1]=='--apply-self-update':\n main()\nelif len(sys.argv)==4 and sys.argv[1]=='--finish-self-update':\n if os.environ.get('GELAND_E2E_FAIL_START')=='1': raise SystemExit(7)\n app=App();app.withdraw()\n def ready():\n  try: acknowledge(sys.argv[2],sys.argv[3],app.client.home)\n  except Exception: app.destroy(); return\n  Path(app.client.home/'new-ui-started.json').write_text(json.dumps({'tk_started':True,'version':'0.3.0'}))\n  app.after(1500,app.destroy)\n app.after(100,ready);app.mainloop()\n","utf-8")
for name,entry in [('update-test-old','helper_entry.py'),('update-test-new','candidate_entry.py')]:
 with (r/(name+'.log')).open('w',encoding='utf-8') as log:
  subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--onefile','--windowed','--name',name,'--paths',str(project),'--distpath',str(r/'bin'),'--workpath',str(r/('build-'+name)),'--specpath',str(r),'--add-data',str(r/'client-config.json')+';.','--add-data',str(project/'assets')+';assets',str(r/entry)],cwd=project,stdout=log,stderr=subprocess.STDOUT,check=True)
reports=[]
for scenario in ('success_verified','startup_failure_verified'):
 root=r/scenario;root.mkdir(exist_ok=True)
 home=root/'home';home.mkdir(exist_ok=True)
 target=root/'GElandManager.exe';shutil.copyfile(r/'bin/update-test-old.exe',target)
 shutil.copyfile(r/'bin/update-test-new.exe',root/'candidate.exe')
 # Wrong embedded version must fail startup acknowledgement and roll back.
 version='0.3.0'
 cat={'schema':1,'sequence':1,'issued_at':int(time.time()),'expires_at':int(time.time())+3600,'components':{'text':{'name':'文字漢化','target':'ge/dictionary.ipf'}},'game_builds':[],'versions':[],'releases':[],'recommended':None,'tools':[], 'manager_update':{'version':version,'sha256':file_hash(root/'candidate.exe'),'size':(root/'candidate.exe').stat().st_size,'url':'https://test.invalid/manager.exe'}}
 (root/'envelope.json').write_text(json.dumps({'payload':cat,'signature':base64.b64encode(key.sign(canonical(cat))).decode()}))
 env=os.environ.copy();env['GELAND_CLIENT_HOME']=str(home);env['GELAND_E2E_ROOT']=str(root)
 if scenario!='success_verified':env['GELAND_E2E_FAIL_START']='1'
 original=file_hash(target)
 parent=subprocess.Popen([str(target),'--trigger'],env=env,cwd=root)
 parent.wait(timeout=25)
 end=time.monotonic()+90
 result=home/'updates/result.json'
 while time.monotonic()<end and not result.exists():time.sleep(.2)
 assert result.exists(),scenario+' no result'
 outcome=json.loads(result.read_text('utf-8'))
 if scenario=='success_verified':
  assert outcome['ok'] and file_hash(target)==file_hash(root/'candidate.exe'),outcome
  assert (home/'new-ui-started.json').exists()
  assert file_hash(Path(outcome['backup']))==original
 else:
  assert not outcome['ok'] and file_hash(target)==original,outcome
  end=time.monotonic()+15
  while time.monotonic()<end and not (home/'old-restarted.txt').exists():time.sleep(.2)
  assert (home/'old-restarted.txt').exists()
 reports.append({'scenario':scenario,'verified':True,'result':outcome['ok']})
print(json.dumps(reports))
(r/'verification.json').write_text(json.dumps(reports,indent=2))
