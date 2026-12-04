#!/usr/bin/env python3
"""Planning only: no enrollment, account quotas, execution or purchasing."""
import argparse, json, math

def plan(accounts, node_price=69.49, backup_price=10.0):
    if type(accounts) is not int or accounts < 1 or any(not math.isfinite(x) or x<0 for x in [node_price,backup_price]):
        raise ValueError('Positive account count and nonnegative estimates required')
    # Includes both master and follower terminals. Ten is an estimate, not a limit.
    nodes = math.ceil(accounts / 10)
    spare = 1 if nodes > 1 else 0
    return dict(accounts=accounts, active_nodes=nodes, spare_nodes=spare,
        per_node=dict(vcpu_minimum=4, ram_gib=16, disk_gib_minimum=120),
        active_ram_gib=16*nodes, active_vcpu_minimum=4*nodes,
        worker_compute_eur=round(nodes*node_price,2),
        spare_compute_eur=round(spare*node_price,2),
        backup_allowance_eur=backup_price,
        subtotal_eur=round((nodes+spare)*node_price+backup_price,2),
        exclusions=['existing Render/Aiven/Cloudflare bills','control-plane redundancy',
                    'database plan upgrade','tax','IPv4','egress overages','Windows licensing'],
        assumptions=dict(ram_per_account_gib=1, base_ram_gib=2, spare_ram_fraction=.25,
                         node_price_eur=node_price, multi_host_implemented=False,
                         real_broker_capacity_certified=False, software_account_limit=False))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--accounts',type=int,nargs='+',default=[10,25,50,100,500])
    p.add_argument('--node-price-eur',type=float,default=69.49)
    p.add_argument('--backup-allowance-eur',type=float,default=10)
    a=p.parse_args()
    print(json.dumps([plan(n,a.node_price_eur,a.backup_allowance_eur) for n in a.accounts],indent=2))
