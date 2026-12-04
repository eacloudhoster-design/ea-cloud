"""Private stdin bootstrap, used only by the Linux credential-checking supervisor."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))

def main():
    try:
        if sys.platform!='win32':raise ValueError()
        packet=json.loads(sys.stdin.buffer.read(65537))
        if set(packet)-{'config','credentials','port','standby'} or not {'config','credentials','port'}.issubset(packet):raise ValueError()
        from demo_worker import from_private_binding
        credentials=packet['credentials']
        if type(credentials) is not dict:raise ValueError()
        options={}
        if packet.get('standby') is True:
            if packet['config'].get('enabled') is not False or packet['config'].get('execution_approved') is not False:raise ValueError()
            def denied_sdk():raise PermissionError('STANDBY_HAS_NO_SDK_CONTROLLER')
            options['_sdk_loader']=denied_sdk
        app=from_private_binding(dict(engine='real-sdk-v1',config=packet['config'],port=packet['port']),_credential_reader=lambda name:credentials[name],**options)
        if packet.get('standby') is True:app.state.operational_mode='standby'
        import uvicorn
        uvicorn.run(app,host='127.0.0.1',port=packet['port'],access_log=False,server_header=False,log_level='critical',timeout_graceful_shutdown=8)
    except Exception:raise SystemExit('ENGINE_WORKER_BOOTSTRAP_REFUSED') from None
if __name__=='__main__':main()
