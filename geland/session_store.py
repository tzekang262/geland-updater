"""Windows per-user DPAPI storage for revocable application sessions only."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import time
from .core import require,no_links
MAGIC=b'GEland-DPAPI-1\x00'

def crypt(data,entropy,decrypt=False):
    require(os.name=='nt','記住登入僅支援 Windows 帳號加密儲存')
    from ctypes import wintypes
    class Blob(ctypes.Structure):
        _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]
    def blob(value):
        buffer=ctypes.create_string_buffer(value)
        return Blob(len(value),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte))),buffer
    source,source_buffer=blob(data);extra,extra_buffer=blob(entropy);result=Blob()
    library=ctypes.WinDLL('crypt32',use_last_error=True);local=ctypes.WinDLL('kernel32',use_last_error=True)
    local.LocalFree.argtypes=[wintypes.HLOCAL];local.LocalFree.restype=wintypes.HLOCAL
    function=library.CryptUnprotectData if decrypt else library.CryptProtectData
    function.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p if decrypt else wintypes.LPCWSTR,ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    ok=function(ctypes.byref(source),None if decrypt else 'GEland login session',ctypes.byref(extra),None,None,1,ctypes.byref(result))
    require(ok,'Windows 無法解密登入狀態，請重新登入' if decrypt else 'Windows 無法安全儲存登入狀態')
    try:return ctypes.string_at(result.data,result.size)
    finally:local.LocalFree(ctypes.cast(result.data,wintypes.HLOCAL))

def location(home,identity):return no_links(Path(home)/('session-'+hashlib.sha256(identity.encode()).hexdigest()+'.dpapi'))

def save(home,identity,token):
    require(isinstance(token,str) and 32<=len(token)<=200,'登入憑證無效')
    path=location(home,identity);path.parent.mkdir(parents=True,exist_ok=True)
    encoded=MAGIC+crypt(json.dumps({'token':token,'saved_at':int(time.time())}).encode(),identity.encode())
    temp=no_links(path.with_suffix('.tmp'));temp.write_bytes(encoded);os.replace(temp,path)

def load(home,identity):
    path=location(home,identity)
    if not path.exists() or os.name!='nt':return ''
    try:
        require(path.stat().st_size<=16384,'加密登入資料過大')
        data=path.read_bytes();require(data.startswith(MAGIC),'加密登入資料無效')
        value=json.loads(crypt(data[len(MAGIC):],identity.encode(),True))
        require(0<=time.time()-value['saved_at']<30*86400,'登入狀態已過期')
        token=value['token'];require(isinstance(token,str) and 32<=len(token)<=200,'登入憑證無效');return token
    except (ValueError,OSError,KeyError,TypeError):path.unlink(missing_ok=True);return ''

def forget(home,identity):location(home,identity).unlink(missing_ok=True)
