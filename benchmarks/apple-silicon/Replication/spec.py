"""Additional measurements on the same two physical units. Does not write to the earlier studies."""
from pathlib import Path
import json,sys
SEED='WN-device-repeat-20261215-r2'
def rows(device):
    assert device in ('M5','A14')
    mac=device=='M5'
    specs=[
        ('Lookups','bench','kwvf',0),
        ('Lengths','bench','fmpy',0),
        ('Profiles','bench','Apbx',0),
        ('Transfer','corpus#','Ab' if mac else 'Ax',0 if mac else 20),
        ('Prefix1s','live1s#','Ap',0 if mac else 25),
        ('Prefix2s','live2s#','Ap',0 if mac else 30),
        ('Host','bench','aehk',0),
        ('Buffers','bench','pstu',0),
        ('Changes','bench','gpjn',0),
        ('Start','bench','pyrb',0) if mac else ('Resident','bench','pyxr',0),
        ('Capacity','packLong','A129',0) if mac else ('Long','packLong','A134',90),
        ('Overlap','packLong' if mac else 'pack8','3452',0 if mac else 10)]
    if mac:specs.extend([('Matched','pack8','3452',0),('TwoShort','pack8','3452',0),('TwoLong','packLong','A134',0)])
    return specs
def schedule(device):
    return dict(seed=SEED,device=device,rows=[list(r)for r in rows(device)])
if __name__=='__main__':
    print(json.dumps([schedule(d)for d in ('M5','A14')],indent=2))
