"""Resolve only an exact contract or one unambiguous broker suffix variant."""
import re

def family(symbol):
    name=symbol.upper()
    # A suffix may be removed; arbitrary alphabetic prefixes and distinct
    # instruments (BTCUSDT, Volatility75/100) must never be conflated.
    match=re.fullmatch(r'([A-Z]{6}|[A-Z]+[0-9]+)(?:[._-].*|M|C|R|PRO|RAW|MICRO|CENT|ECN|CASH)?',name)
    return match.group(1) if match else name

def allowed_symbol(symbol, allowed):
    return '*' in allowed or symbol in allowed or any(family(symbol)==s.upper() for s in allowed)

def resolve_symbol(symbol, names):
    names=set(names)
    if symbol in names:return symbol
    base=family(symbol)
    matches=[name for name in names if family(name)==base]
    if len(matches)!=1:raise ValueError('BROKER_SYMBOL_MAPPING_AMBIGUOUS' if matches else 'BROKER_SYMBOL_UNAVAILABLE')
    return matches[0]
