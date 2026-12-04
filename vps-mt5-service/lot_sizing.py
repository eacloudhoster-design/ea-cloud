"""Broker-contract lot sizing. Returns a plan; never submits an order."""
from decimal import Decimal,ROUND_FLOOR
import math

def positive(value):
    if type(value) not in (int,float) or not math.isfinite(value) or value<=0:raise ValueError('Positive finite sizing input required')
    return value

def size_lots(mt5,symbol,side,method,*,volume=None,source_equity=None,multiplier=1,risk_percent=None,stop_loss=None,cost_per_lot=None,entry_price=None,max_lots):
    if side not in (0,1):raise ValueError('Market side required')
    info=mt5.symbol_info(symbol);account=mt5.account_info();tick=mt5.symbol_info_tick(symbol)
    if info is None or account is None or tick is None:raise ValueError('Sizing snapshot unavailable')
    entry=positive(entry_price if entry_price is not None else tick.ask if side==0 else tick.bid);cap=positive(max_lots)
    if method=='fixed':raw=positive(volume)
    elif method=='multiplier':raw=positive(volume)*positive(multiplier)
    elif method=='equity_ratio':raw=positive(volume)*positive(account.equity)/positive(source_equity)*positive(multiplier)
    elif method=='risk_percent':
        pct=positive(risk_percent)
        if pct>100:raise ValueError('Risk percentage exceeds equity')
        stop=positive(stop_loss)
        if (side==0 and stop>=entry) or (side==1 and stop<=entry):raise ValueError('Protective stop on incorrect side')
        # Broker calculates cross-currency and instrument-specific loss; no pip-value assumptions.
        profit=mt5.order_calc_profit(side,symbol,1.0,entry,stop)
        if type(profit) not in (int,float) or not math.isfinite(profit) or profit>=0:raise ValueError('Broker stop-loss valuation unavailable')
        costs=positive(cost_per_lot) # Explicit commission/spread/slippage/close-out reserve.
        raw=positive(account.equity)*pct/100/(-profit+costs)
    else:raise ValueError('Unsupported lot-sizing method')
    step=Decimal(str(positive(info.volume_step)));minimum=Decimal(str(positive(info.volume_min)))
    maximum=Decimal(str(min(positive(info.volume_max),cap)))
    lots=(min(Decimal(str(positive(raw))),maximum)/step).to_integral_value(rounding=ROUND_FLOOR)*step
    if lots<minimum:raise ValueError('Sized volume below broker minimum; risk is not increased')
    margin=mt5.order_calc_margin(side,symbol,float(lots),entry)
    if type(margin) not in (int,float) or not math.isfinite(margin) or margin<0 or margin>positive(account.margin_free):raise ValueError('Insufficient or unavailable free margin')
    return {'lots':float(lots),'entry':entry,'estimated_margin':margin,'method':method,'submitted':False}
