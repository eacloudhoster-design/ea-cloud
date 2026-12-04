#!/usr/bin/python3
"""Create immutable management release with only its DB pool cap changed.
No credentials, schema, app routes or account data are read or modified.
"""
import argparse,hashlib,json,os,shutil
from pathlib import Path

def apply(source,destination):
 if destination.exists():raise ValueError('DESTINATION_MUST_BE_NEW')
 relative=Path('artifacts/api-server/dist/index.mjs');original=(source/relative).read_text()
 old='function createDatabasePool(connectionString) {\n  const pool2 = new esm_default.Pool({\n    connectionString,\n    max: 10,'
 if original.count(old)!=1:raise ValueError('REVIEW_POOL_FACTORY_BEFORE_DEPLOYMENT')
 patched=original.replace(old,old.replace('max: 10,',"max: 1,\n    application_name: 'ea-cloud-vps-management',"))
 shutil.copytree(source,destination,copy_function=os.link,symlinks=True)
 target=destination/relative;target.unlink();target.write_text(patched)
 proof={'source':str(source),'destination':str(destination),'management_pool_max':1,'source_sha256':hashlib.sha256(original.encode()).hexdigest(),'patched_sha256':hashlib.sha256(patched.encode()).hexdigest(),'only_change':'management createDatabasePool max10 to max1 plus application_name'}
 (destination/'DATABASE_BUDGET_PATCH.json').write_text(json.dumps(proof,indent=2)+'\n');return proof
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('destination',type=Path);a=p.parse_args();print(json.dumps(apply(a.source,a.destination)))
