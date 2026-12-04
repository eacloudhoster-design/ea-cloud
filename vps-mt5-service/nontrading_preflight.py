"""Official SDK order_check only. This module never calls order_send."""
import math,ntpath,time
from decimal import Decimal,ROUND_FLOOR

def preflight(mt5,config,password):
    report={'read_only':True,'order_send_called':False,'financial_trades':0,'execution_enabled':False,'checks':[]}
    try:
        expected_mode=0 if config['account_mode']=='demo' else 2
        if expected_mode==2 and config.get('allow_live_readonly') is not True:raise ValueError()
        if not mt5.initialize(config['terminal_path'],login=config['login'],server=config['server'],password=password,portable=True,timeout=15000):raise ValueError()
        a=mt5.account_info();t=mt5.terminal_info();normalize=lambda p:ntpath.normcase(ntpath.normpath(p))
        directory=normalize(ntpath.dirname(config['terminal_path']))
        if not a or (a.login,a.server,a.trade_mode)!=(config['login'],config['server'],expected_mode) or not t or not t.connected or t.trade_allowed or any(normalize(getattr(t,k,''))!=directory for k in ('path','data_path')):raise ValueError()
        before_positions=mt5.positions_get();before_orders=mt5.orders_get()
        if before_positions is None or before_orders is None:raise ValueError()
        symbols=mt5.symbols_get()
        if symbols is None:raise ValueError()
        ordered=sorted((s for s in symbols if getattr(s,'trade_mode',0)!=0),key=lambda s:(not s.name.upper().startswith('EURUSD'),not getattr(s,'visible',False),len(s.name)))
        if not ordered:raise ValueError()
        symbol=ordered[0].name
        if not mt5.symbol_select(symbol,True):raise ValueError()
        info=mt5.symbol_info(symbol);tick=mt5.symbol_info_tick(symbol)
        if not info or not tick or any(not math.isfinite(float(getattr(tick,k,0))) or getattr(tick,k,0)<=0 for k in ('ask','bid')):raise ValueError()
        quantum=Decimal(str(getattr(info,'trade_tick_size',0) or info.point))
        quantize=lambda x:float((Decimal(str(x))/quantum).to_integral_value(rounding=ROUND_FLOOR)*quantum)
        distance=max(float(info.point)*(2*(info.trade_stops_level+info.trade_freeze_level)+20),float(quantum)*20)
        volume=float(info.volume_min)
        report.update(symbol=symbol,volume=volume,broker_order_mode=int(info.order_mode),broker_expiration_mode=int(info.expiration_mode),quote_timestamp_msc=int(getattr(tick,'time_msc',0)),observed_at=time.time())
        for kind in (2,3,4,5,6,7):
            flag=2 if kind in (2,3) else 4 if kind in (4,5) else 8
            if not int(info.order_mode)&flag:
                report['checks'].append({'order_type':kind,'advertised':False,'submitted':False});continue
            buy=kind in (2,4,6)
            price=tick.bid-distance if kind in (2,5,7) else tick.ask+distance
            request={'action':5,'symbol':symbol,'volume':volume,'type':kind,'price':quantize(price),'sl':quantize(price-2*distance if buy else price+2*distance),'tp':quantize(price+2*distance if buy else price-2*distance),'type_time':0,'type_filling':2,'magic':18751117,'comment':'EACloudCheckOnly'}
            if kind in (6,7):request['stoplimit']=quantize(price-distance/2 if buy else price+distance/2)
            result=mt5.order_check(request)
            report['checks'].append({'order_type':kind,'advertised':True,'retcode':int(result.retcode) if result is not None else None,'submitted':False})
        after_positions=mt5.positions_get();after_orders=mt5.orders_get()
        tickets=lambda rows:sorted(int(r.ticket) for r in rows)
        if after_positions is None or after_orders is None:raise ValueError()
        report['positions_unchanged']=tickets(before_positions)==tickets(after_positions);report['orders_unchanged']=tickets(before_orders)==tickets(after_orders)
        report['success']=report['positions_unchanged'] and report['orders_unchanged']
    except Exception:report.update(success=False,code='NONTRADING_PREFLIGHT_UNAVAILABLE')
    finally:mt5.shutdown()
    return report
