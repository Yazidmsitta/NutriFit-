"""Download pinned FoodSeg103 shards using verified resumable HTTP ranges."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import time
import urllib.request

ROOT = Path(__file__).resolve().parent/'foodseg103_source'
BLOCK = 1024*1024

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    manifest=json.loads((ROOT/'manifest.json').read_bytes())
    revision=manifest['revision']
    entries=sorted([e for e in manifest['files'] if e.get('lfs')], key=lambda e:e['size'])
    tasks=[]
    for e in entries:
        dest=ROOT/e['path']
        if dest.exists() and sha(dest)==e['lfs']['oid']:
            print('EXISTS',e['path'],flush=True)
            continue
        parts=ROOT/'ranges_1mb'/Path(e['path']).name
        parts.mkdir(parents=True,exist_ok=True)
        for start in range(0,e['size'],BLOCK):
            end=min(start+BLOCK,e['size'])-1
            part=parts/f'{start:012d}.part'
            if part.exists() and part.stat().st_size==end-start+1:
                continue
            tasks.append((e, start,end,part))
    def fetch(task):
        e,start,end,part=task
        url=f"https://huggingface.co/datasets/EduardoPacheco/FoodSeg103/resolve/{revision}/{e['path']}?download=true&range_start={start}&range_end={end}"
        for attempt in range(6):
            try:
                request=urllib.request.Request(url+'&attempt='+str(attempt),headers={'Range':f'bytes={start}-{end}'})
                with urllib.request.urlopen(request,timeout=90) as response:
                    if response.status!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/'):
                        raise ValueError('Unexpected range response.')
                    temporary=part.with_suffix('.partial')
                    with temporary.open('wb') as out:
                        remaining=end-start+1
                        while remaining:
                            data=response.read(min(64*1024,remaining))
                            if not data:raise ValueError('Truncated range.')
                            out.write(data);remaining-=len(data)
                temporary.replace(part)
                return end-start+1
            except Exception as error:
                if attempt==5:raise
                print('RETRY',Path(e['path']).name,start,type(error).__name__,str(error),flush=True)
                time.sleep(min(5*(attempt+1),25))
    done=0
    with ThreadPoolExecutor(max_workers=32) as pool:
        for future in as_completed([pool.submit(fetch,t) for t in tasks]):
            done+=future.result()
            print('DOWNLOADED_MB',round(done/1e6),flush=True)
    for e in entries:
        dest=ROOT/e['path']
        if dest.exists() and sha(dest)==e['lfs']['oid']:continue
        parts=ROOT/'ranges_1mb'/Path(e['path']).name
        assembled=dest.with_suffix('.assembled')
        with assembled.open('wb') as out:
            for start in range(0,e['size'],BLOCK):
                part=parts/f'{start:012d}.part'
                with part.open('rb') as source:
                    while block:=source.read(1024*1024):out.write(block)
        if assembled.stat().st_size!=e['size'] or sha(assembled)!=e['lfs']['oid']:
            raise ValueError(f'Invalid file hash {dest}')
        assembled.replace(dest)
        # Retain partial downloads from earlier attempts. Reclaim verified range blocks only.
        for part in parts.glob('*.part'):part.unlink()
        print('SHA256 VERIFIED',dest,flush=True)
    print('DOWNLOAD COMPLETE',flush=True)

if __name__=='__main__':main()
