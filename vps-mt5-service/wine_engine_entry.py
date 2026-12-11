"""Private stdin bootstrap, used only by the Linux credential-checking supervisor."""
import json,sys,time,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))

def main():
    began=time.perf_counter();timings={'financial_orders':0,'observed_at':time.time()}
    try:
        if sys.platform!='win32':raise ValueError()
        packet=json.loads(sys.stdin.buffer.read(65537))
        if set(packet)-{'config','credentials','port','standby'} or not {'config','credentials','port'}.issubset(packet):raise ValueError()
        timings['packet_ms']=round((time.perf_counter()-began)*1000,3)
        imported=time.perf_counter()
        from demo_worker import from_private_binding
        timings['worker_import_ms']=round((time.perf_counter()-imported)*1000,3)
        credentials=packet['credentials']
        if type(credentials) is not dict:raise ValueError()
        options={}
        if packet.get('standby') is True:
            if packet['config'].get('enabled') is not False or packet['config'].get('execution_approved') is not False:raise ValueError()
            def denied_sdk():raise PermissionError('STANDBY_HAS_NO_SDK_CONTROLLER')
            options['_sdk_loader']=denied_sdk
        bound=time.perf_counter()
        app=from_private_binding(dict(engine='real-sdk-v1',config=packet['config'],port=packet['port']),_credential_reader=lambda name:credentials[name],**options)
        timings['binding_ms']=round((time.perf_counter()-bound)*1000,3)
        target=Path(packet['config']['journal_path']).with_name('engine-startup-timing.json')
        def record(stage):
            timings[stage]=round((time.perf_counter()-began)*1000,3)
            try:
                temporary=target.with_name('.engine-startup-'+str(os.getpid())+'.json')
                temporary.write_text(json.dumps(timings));os.replace(temporary,target)
            except OSError:pass # Diagnostic failure never changes trading authority.
        from contextlib import asynccontextmanager
        lifecycle=app.router.lifespan_context
        @asynccontextmanager
        async def timed_lifecycle(app):
            async with lifecycle(app):
                record('http_lifespan_ready_ms');yield
        app.router.lifespan_context=timed_lifecycle
        @app.middleware('http')
        async def timed_snapshot(request,call_next):
            response=await call_next(request)
            if request.url.path=='/v1/account-status' and response.status_code==200 and 'broker_snapshot_ready_ms' not in timings:record('broker_snapshot_ready_ms')
            return response
        if packet.get('standby') is True:app.state.operational_mode='standby'
        imported=time.perf_counter()
        import uvicorn
        timings['uvicorn_import_ms']=round((time.perf_counter()-imported)*1000,3)
        uvicorn.run(app,host='127.0.0.1',port=packet['port'],access_log=False,server_header=False,log_level='critical',timeout_graceful_shutdown=8)
    except Exception:raise SystemExit('ENGINE_WORKER_BOOTSTRAP_REFUSED') from None
if __name__=='__main__':main()
