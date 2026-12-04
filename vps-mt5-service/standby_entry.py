"""Native non-executing standby. Never imports or dispatches a broker SDK."""
import hmac,json,sys
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse

def app_from_packet(packet):
    if set(packet)!={'protocol','port','token'} or packet['protocol']!='ea-denied-standby-v1':raise ValueError('Invalid standby packet')
    if type(packet['port']) is not int or not 1024<=packet['port']<=65535:raise ValueError('Invalid standby port')
    token=packet['token']
    if not isinstance(token,str) or len(token)<32:raise ValueError('Invalid standby authentication')
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    @app.middleware('http')
    async def guard(request:Request,call_next):
        if not hmac.compare_digest(request.headers.get('authorization','').encode(),('Bearer '+token).encode()):
            return JSONResponse({'success':False,'message':'Unauthorized'},status_code=401)
        if request.method!='GET' or request.url.path!='/livez':
            return JSONResponse({'success':False,'code':'STANDBY_HAS_NO_SDK_CONTROLLER','submission_started':False,'retriable':False},status_code=503)
        return await call_next(request)
    @app.get('/livez')
    def livez():
        return {'service':'account-worker','process_alive':True,'sdk_checked':False,'operational_mode':'standby','sdk_dispatch_permitted':False,'execution_readiness_claimed':False}
    return app

def main():
    packet=json.loads(sys.stdin.buffer.read(65537));app=app_from_packet(packet)
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=packet['port'],access_log=False,server_header=False,log_level='critical',timeout_graceful_shutdown=5)
if __name__=='__main__':
    try:main()
    except Exception:raise SystemExit('STANDBY_BOOTSTRAP_REFUSED') from None
