"""Read a Windows shortcut with IShellLinkW (no ANSI filename conversion)."""
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import sys
import uuid

class GUID(ctypes.Structure):
    _fields_=[('bytes',ctypes.c_ubyte*16)]
    def __init__(self,value):super().__init__((ctypes.c_ubyte*16).from_buffer_copy(uuid.UUID(value).bytes_le))

def read_shortcut(path):
    ole=ctypes.OleDLL('ole32')
    ole.CoInitialize.argtypes=[ctypes.c_void_p];ole.CoInitialize.restype=ctypes.c_long
    initialized=ole.CoInitialize(None)
    if initialized not in (0,1,-2147417850):raise OSError('COM initialization failed')
    ole.CoCreateInstance.argtypes=[ctypes.POINTER(GUID),ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(GUID),ctypes.POINTER(ctypes.c_void_p)]
    ole.CoCreateInstance.restype=ctypes.c_long
    link=ctypes.c_void_p();persist=ctypes.c_void_p()
    def call(obj,index,result,*types):
        table=ctypes.cast(obj,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(result,ctypes.c_void_p,*types)(table[index])
    def check(result):
        if result<0:raise OSError('Shortcut HRESULT '+hex(result&0xffffffff))
    try:
        check(ole.CoCreateInstance(ctypes.byref(GUID('00021401-0000-0000-C000-000000000046')),None,1,ctypes.byref(GUID('000214F9-0000-0000-C000-000000000046')),ctypes.byref(link)))
        check(call(link,0,ctypes.c_long,ctypes.POINTER(GUID),ctypes.POINTER(ctypes.c_void_p))(link,ctypes.byref(GUID('0000010b-0000-0000-C000-000000000046')),ctypes.byref(persist)))
        check(call(persist,5,ctypes.c_long,wintypes.LPCWSTR,wintypes.DWORD)(persist,str(Path(path).resolve()),0))
        target=ctypes.create_unicode_buffer(32768);working=ctypes.create_unicode_buffer(32768)
        check(call(link,3,ctypes.c_long,wintypes.LPWSTR,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD)(link,target,len(target),None,4))
        check(call(link,8,ctypes.c_long,wintypes.LPWSTR,ctypes.c_int)(link,working,len(working)))
        return {'target':target.value,'working':working.value}
    finally:
        for obj in (persist,link):
            if obj.value:call(obj,2,wintypes.ULONG)(obj)
        if initialized in (0,1):ole.CoUninitialize()

if __name__=='__main__':print(json.dumps(read_shortcut(sys.argv[1]),ensure_ascii=True))
