#!/usr/bin/env python3
"""Mode-bound owner approval preparation; no worker activation, stop clearance or orders.

Demo is the default. Live policy preparation additionally requires explicit matching
account/source modes and live_execution_confirmed=true from original owners.
"""
import importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('prepare_execution_policy',Path(__file__).with_name('prepare-demo-bot-policy.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
if __name__=='__main__':
 try:m.main()
 except Exception:raise SystemExit('EXECUTION_POLICY_HELD: verify original owners, explicit modes, risk and reviewed helper') from None
