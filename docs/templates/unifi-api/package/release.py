"""Allowlisted release, never traverses the repository or secrets directories."""
import argparse
import hashlib
from pathlib import Path
import re
import zipfile
import build_dashboard

ROOT=Path(__file__).resolve().parent
FILES=('app.py','build_dashboard.py','dashboard.json','dashboard.compact.json','Dockerfile','compose.yaml','datasource.example.yaml','env.example','NOTICE','LICENSE','README.md','VALIDATION.md','HOMOLOGATION.md','VERSIONS.json','test_app.py','release.py')


def release(output):
    if output.exists():
        raise ValueError('output_exists')
    files={n:(ROOT/n).read_bytes() for n in FILES}
    asset=ROOT/'assets/iop-signature.svg'
    if not asset.exists():
        asset=ROOT.parent/'assets/iop-signature.svg'
    files['assets/iop-signature.svg']=asset.read_bytes()
    for name,raw in files.items():
        content=raw.decode('utf-8')
        if re.search(r'(?i)mar[n]ep|172\.16\.|(?:[0-9a-f]{2}:){5}[0-9a-f]{2}|BEGIN (?:OPENSSH|RSA|EC) PRIVATE KEY',content):
            raise ValueError('private_pattern:'+name)
    files['SHA256SUMS']=''.join(hashlib.sha256(raw).hexdigest()+'  '+name+'\n' for name,raw in sorted(files.items())).encode()
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED) as z:
        for name,raw in sorted(files.items()):
            info=zipfile.ZipInfo('iop-unifi-api/'+name,date_time=(2026,12,3,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,raw)
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        for line in files['SHA256SUMS'].decode().splitlines():
            h,n=line.split('  ',1)
            assert hashlib.sha256(z.read('iop-unifi-api/'+n)).hexdigest()==h
    print('ZIP SHA-256',hashlib.sha256(output.read_bytes()).hexdigest())
    print('Files verified:',len(files))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    release(p.parse_args().output)
