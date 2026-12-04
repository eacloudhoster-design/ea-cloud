#!/usr/bin/env python3
"""Pure read-only daily-entry risk calculation. Never resets or writes a baseline."""
import math

def daily_entry_risk(baseline,equity,limit):
 def positive(value):return type(value) in (int,float) and math.isfinite(value) and value>0
 if not positive(equity) or not positive(limit) or limit>100 or baseline is not None and not positive(baseline):
  return {'passed':False,'reason':'DAILY_RISK_UNAVAILABLE','baseline_changed':False}
 if baseline is None:
  return {'passed':True,'reason':'NEW_UTC_DAY_BASELINE_PENDING_ENGINE_CHECK','baseline_changed':False,'baseline':None,'equity':equity,'limit_percent':limit,'drawdown_percent':None}
 drawdown=100*(baseline-equity)/baseline
 return {'passed':drawdown<limit,'reason':'DAILY_RISK_WITHIN_LIMIT' if drawdown<limit else 'DAILY_DRAWDOWN_LIMIT_REACHED','baseline_changed':False,'baseline':baseline,'equity':equity,'limit_percent':limit,'drawdown_percent':drawdown}
