import argparse
from pathlib import Path
import boto3
p=argparse.ArgumentParser(); p.add_argument('--bucket',required=True); p.add_argument('--folder',type=Path,required=True); p.add_argument('--prefix',required=True); a=p.parse_args(); s=boto3.client('s3')
for f in a.folder.rglob('*'):
    if f.is_file():
        key=a.prefix.strip('/')+'/'+f.relative_to(a.folder).as_posix(); s.upload_file(str(f),a.bucket,key); print(key)
