"""Restore an approved source observer URL through MT5's normal Options dialog.
Windows UI only: no broker SDK, terminal trading permission, or financial API.
"""
import json,sys,time,re
ORIGIN='https://eacloudhoster.online'
def validate(value):
    if set(value)!={'origin','terminal_path','login'} or value['origin']!=ORIGIN or type(value['login']) is not int or value['login']<1:raise ValueError('Invalid source network binding')
    if not isinstance(value['terminal_path'],str) or not value['terminal_path'].lower().endswith('\\terminal64.exe'):raise ValueError('Invalid terminal path')
    return value

def restore(value):
    import ctypes as C
    from ctypes import wintypes as W
    value=validate(value);u=C.WinDLL('user32',use_last_error=True);k=C.WinDLL('kernel32',use_last_error=True)
    u.SendMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM];u.SendMessageW.restype=C.c_ssize_t
    u.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,C.c_int];u.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
    callback=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def text(h):
        b=C.create_unicode_buffer(1024);u.GetWindowTextW(h,b,len(b));return b.value
    def cls(h):
        b=C.create_unicode_buffer(256);u.GetClassNameW(h,b,len(b));return b.value
    def windows(parent=None):
        out=[]
        def visit(h,l):
            if u.IsWindowVisible(h):out.append(h)
            return True
        if parent is None:u.EnumWindows(callback(visit),0)
        else:u.EnumChildWindows(parent,callback(visit),0)
        return out
    mains=[h for h in windows() if cls(h)=='MetaQuotes::MetaTrader::5.00']
    if len(mains)!=1:raise ValueError('Unique bound source terminal required')
    main=mains[0];pid=W.DWORD();u.GetWindowThreadProcessId(main,C.byref(pid))
    k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
    process=k.OpenProcess(0x438,False,pid.value)
    if not process:raise ValueError('Bound source process unavailable')
    k.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    image=C.create_unicode_buffer(2048);length=W.DWORD(len(image))
    if not k.QueryFullProcessImageNameW(process,0,image,C.byref(length)) or image.value.casefold()!=value['terminal_path'].casefold() or not re.search(r'(?<!\d)'+str(value['login'])+r'(?!\d)',text(main)):raise ValueError('Source terminal identity mismatch')
    def options():
        for h in windows():
            owner=W.DWORD();u.GetWindowThreadProcessId(h,C.byref(owner))
            if owner.value!=pid.value or cls(h)!='#32770':continue
            kids=windows(h)
            if any(text(x)=='Allow WebRequest for listed URL:' for x in kids):return h,kids
        return None
    if not options():
        u.SetForegroundWindow(main)
        u.keybd_event(0x11,0,0,0);u.keybd_event(0x4f,0,0,0);u.keybd_event(0x4f,0,2,0);u.keybd_event(0x11,0,2,0)
        for _ in range(40):
            if options():break
            time.sleep(.25)
    opened=options()
    if not opened:raise ValueError('Source Expert Advisors options unavailable')
    dialog,kids=opened
    def button(label):
        found=[h for h in kids if cls(h)=='Button' and text(h)==label]
        if len(found)!=1:raise ValueError('Unique source permission control required')
        return found[0]
    algo=button('Allow algorithmic trading');dll=button('Allow DLL imports (potentially dangerous, enable only for trusted applications)')
    initial=(u.SendMessageW(algo,0xf0,0,0),u.SendMessageW(dll,0xf0,0,0))
    if initial!=(0,0):raise ValueError('Read-only source trading and DLL permissions required')
    lists=[h for h in kids if cls(h)=='SysListView32']
    if len(lists)!=1:raise ValueError('Unique source URL list required')
    urls=lists[0]
    k.VirtualAllocEx.argtypes=[W.HANDLE,C.c_void_p,C.c_size_t,W.DWORD,W.DWORD];k.VirtualAllocEx.restype=C.c_void_p
    k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.c_void_p];k.WriteProcessMemory.argtypes=k.ReadProcessMemory.argtypes
    address=k.VirtualAllocEx(process,None,4096,0x3000,4)
    if not address:raise ValueError('Source URL inspection unavailable')
    def key(code):
        u.SetForegroundWindow(dialog);u.keybd_event(code,0,0,0);u.keybd_event(code,0,2,0);time.sleep(.2)
    def edit_row(index):
        u.SendMessageW(urls,0x1013,index,0)
        rectangle=W.RECT(0,0,0,0)
        if not k.WriteProcessMemory(process,address,C.byref(rectangle),C.sizeof(rectangle),None):raise ValueError('Source URL row unavailable')
        if not u.SendMessageW(urls,0x100e,index,address) or not k.ReadProcessMemory(process,address,C.byref(rectangle),C.sizeof(rectangle),None):raise ValueError('Source URL row bounds unavailable')
        x=min(rectangle.right-5,80);y=(rectangle.top+rectangle.bottom)//2
        point=W.POINT(x,y);u.ClientToScreen.argtypes=[W.HWND,C.POINTER(W.POINT)]
        if not u.ClientToScreen(urls,C.byref(point)):raise ValueError('Source URL control unavailable')
        u.SetForegroundWindow(dialog);u.SetCursorPos(point.x,point.y)
        for _ in range(2):u.mouse_event(2,0,0,0,0);u.mouse_event(4,0,0,0,0);time.sleep(.04)
        time.sleep(.3)
        edits=[h for h in windows(dialog) if cls(h)=='Edit']
        if len(edits)!=1:raise ValueError('Source URL editor unavailable')
        return edits[0]
    def labels():
        # MT5 uses a virtual list. Read through its normal URL edit dialog;
        # LVM_GETITEMTEXT cannot read virtual list data.
        count=u.SendMessageW(urls,0x1004,0,0)
        if not 0<=count<=64:raise ValueError('Source URL list requires manual review')
        values=[]
        for i in range(count):
            edit=edit_row(i);buffer=C.create_unicode_buffer(1024);u.SendMessageW(edit,0x0d,len(buffer),C.addressof(buffer));values.append(buffer.value);key(0x1b)
        return values
    try:
        before=labels();changed=False
        if not any(v.rstrip('/')==ORIGIN for v in before):
            placeholder=next((i for i,v in enumerate(before) if not v.strip() or v.startswith('add new URL')),None)
            if placeholder is None and before:raise ValueError('Source URL insertion placeholder unavailable')
            edit=edit_row(placeholder if placeholder is not None else 0)
            u.SetWindowTextW.argtypes=[W.HWND,W.LPCWSTR]
            if not u.SetWindowTextW(edit,ORIGIN):raise ValueError('Source URL edit failed')
            u.SetForegroundWindow(dialog);u.keybd_event(0x0d,0,0,0);u.keybd_event(0x0d,0,2,0);time.sleep(.5)
            if not any(v.rstrip('/')==ORIGIN for v in labels()):raise ValueError('Source URL was not retained')
            changed=True
        web=button('Allow WebRequest for listed URL:')
        if u.SendMessageW(web,0xf0,0,0)!=1:u.SendMessageW(web,0xf5,0,0);changed=True
        if (u.SendMessageW(algo,0xf0,0,0),u.SendMessageW(dll,0xf0,0,0))!=initial:raise ValueError('Source trading permissions changed')
        u.SendMessageW(button('OK'),0xf5,0,0)
        return {'source_url_configured':True,'changed':changed,'algorithmic_trading_enabled':False,'dll_imports_enabled':False,'financial_requests':0}
    finally:
        k.VirtualFreeEx.argtypes=[W.HANDLE,C.c_void_p,C.c_size_t,W.DWORD];k.VirtualFreeEx(process,address,0,0x8000);k.CloseHandle.argtypes=[W.HANDLE];k.CloseHandle(process)

if __name__=='__main__':
    try:print(json.dumps(restore(json.loads(sys.stdin.read(8193)))))
    except Exception as error:
        print(json.dumps({'source_url_configured':False,'error':str(error),'financial_requests':0}));raise SystemExit(1)
