#!/usr/bin/env python3
"""Exercise a pinned Playwright MCP release with synthetic HTML in an offline container."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
from uuid import uuid4

IMAGE = "mcr.microsoft.com/playwright@sha256:57fae5814f69e51732ca6f6c664ba86629761d276d2c2b7b6bc2bbba2c453f0c"
RELEASE_SHA512 = "fc4f417bef023f453a1efce32cd44b890510f362060622da524696d167950d738fd4c2526cee024374b0cbd633bc6215523fb16d09f600cd6ca4e799b6d5ea92"
DEP_CONTENT_SHA = "8f6b6f1a7213758232208e2a79266dbb349a9379fc5b5a7e3bab3e1af0e832dd"
DRIVER = """import fcntl,json,os,select,socket,struct,subprocess,time,urllib.parse
worker=[]
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as net:
    for _,name in socket.if_nameindex():
        req=struct.pack('16sH14x',name.encode(),0)
        flags=struct.unpack('16sH14x',fcntl.ioctl(net.fileno(),0x8913,req))[1]
        if flags&1: worker.append(name)
status=dict(line.strip().split(':',1) for line in open('/proc/self/status') if ':' in line)
isolation={'onlyLoopbackUp': worker==['lo'], 'zeroCaps': int(status['CapEff'],16)==0,
           'noNewPrivileges': status['NoNewPrivs'].strip()=='1',
           'nonRoot': os.getuid()==65534, 'noDockerSocket': not os.path.exists('/var/run/docker.sock'),
           'noCredentials': not any(t in n.upper() for n in os.environ for t in ('TOKEN','SECRET','PASSWORD','API_KEY'))}
if not all(isolation.values()): raise RuntimeError('isolation refused')
html='<meta charset=utf-8><h1>카탈로그 실습</h1><p>로컬 목록 3건</p><p style="display:none">Excluded marker</p>'
url='data:text/html;charset=utf-8,'+urllib.parse.quote(html)
direct=subprocess.check_output(['node','-e', '''const { chromium }=require('playwright');
(async()=>{const b=await chromium.launch({headless:true});
try{const p=await b.newPage();await p.goto(process.argv[1]);console.log(await p.locator('body').innerText());}finally{await b.close()}})();''',url], timeout=18,text=True).strip()
p=subprocess.Popen(['node','dist/index.js'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
def request(req_id,method,params):
    msg={'jsonrpc':'2.0','method':method,'params':params}
    if req_id is not None: msg['id']=req_id
    p.stdin.write(json.dumps(msg)+'\\n')
    p.stdin.flush()
    if req_id is None: return {}
    deadline=time.monotonic()+16
    while time.monotonic()<deadline:
        if not select.select([p.stdout],[],[],max(0,deadline-time.monotonic()))[0]: break
        line=p.stdout.readline()
        if not line: break
        answer=json.loads(line)
        if answer.get('id')==req_id: return answer
    return {'timeout':method}
try:
    startup=request(1,'initialize',{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'catalog-local-practice','version':'1'}})
    request(None,'notifications/initialized',{})
    tools=request(2,'tools/list',{})
    listed=[entry['name'] for entry in tools.get('result',{}).get('tools',[])]
    opened=request(3,'tools/call',{'name':'playwright_navigate','arguments':{'url':url,'browserType':'chromium','headless':True,'timeout':5000}})
    text=request(4,'tools/call',{'name':'playwright_get_visible_text','arguments':{}})
    captured=' '.join(c.get('text','') for c in text.get('result',{}).get('content',[]))
    expected=lambda s: '카탈로그 실습' in s and '로컬 목록 3건' in s and 'Excluded marker' not in s
    result={'isolation':isolation, 'baselineBody':direct, 'serverInfo':startup.get('result',{}).get('serverInfo'),
        'listedExpectedTools':all(t in listed for t in ('playwright_navigate','playwright_get_visible_text')),
        'navigation':opened.get('result',opened).get('content',opened),
        'visibleText': captured, 'baselinePassed':expected(direct),
        'mcpPassed':expected(captured) and not text.get('result',{}).get('isError',False)}
    print(json.dumps(result,ensure_ascii=False))
finally:
    p.terminate()
    try: p.communicate(timeout=4)
    except subprocess.TimeoutExpired: p.kill(); p.communicate()
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, help="Registry release tarball pinned to SHA-512")
    parser.add_argument("dependencies", type=Path, help="Reviewed lockfile npm-ci archive")
    args = parser.parse_args()
    if hashlib.sha512(args.release.read_bytes()).hexdigest() != RELEASE_SHA512:
        raise ValueError("MCP release digest changed")
    digest = hashlib.sha256()
    with tarfile.open(args.dependencies, "r:") as dependencies:
        members = sorted(dependencies.getmembers(), key=lambda item: item.name)
        if len({item.name for item in members}) != len(members):
            raise ValueError("Duplicate names in dependency staging")
        for member in members:
            path = PurePosixPath(member.name)
            if not path.parts or path.parts[0] != "node_modules" or ".." in path.parts:
                raise ValueError("Unexpected dependency archive member")
            if not (member.isfile() or member.isdir()):
                raise ValueError("Dependency staging includes links or special files")
            if member.isfile():
                digest.update(member.name.encode() + b"\0")
                digest.update(hashlib.file_digest(dependencies.extractfile(member), "sha256").digest())
    if digest.hexdigest() != DEP_CONTENT_SHA:
        raise ValueError("Dependency staging content digest changed")
    container = "catalog-mcp-" + uuid4().hex[:16]
    docker = ["docker", "--context", "desktop-linux"]
    command = [*docker,"run","--rm","--name",container,"--pull","never","-i","--network","none",
       "--read-only","--cap-drop","ALL","--security-opt","no-new-privileges=true",
       "--user","65534:65534","--pids-limit","128","--memory","768m","--cpus","1",
       "--tmpfs","/tmp:rw,nosuid,size=384m,mode=1777","-e","HOME=/tmp",
       "-e","PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1",IMAGE,"sh","-eu","-c",
       "mkdir /tmp/work; cd /tmp/work; tar -xf -; tar -xzf release.tgz --strip-components=1; python3 -I -S driver.py"]
    try:
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdin, mode="w|") as payload:
                payload.add(args.release, arcname="release.tgz", recursive=False)
                with tarfile.open(args.dependencies, "r:") as dependencies:
                    for item in dependencies.getmembers():
                        payload.addfile(item, dependencies.extractfile(item) if item.isfile() else None)
                driver = DRIVER.encode()
                member = tarfile.TarInfo("driver.py")
                member.size = len(driver)
                payload.addfile(member, io.BytesIO(driver))
            proc.stdin.close()
            proc.stdin = None
            stdout, stderr = proc.communicate(timeout=74)
        if proc.returncode:
            raise RuntimeError(f"Offline MCP runtime failed ({proc.returncode}): {stderr.decode(errors='replace')[-600:]}")
        result = json.loads(stdout)
        result.update({"image":IMAGE,"releaseSha512":RELEASE_SHA512,"dependenciesContentSha256":DEP_CONTENT_SHA})
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if not result["mcpPassed"]:
            raise SystemExit(1)
    except subprocess.TimeoutExpired:
        subprocess.run([*docker,"stop","--time","0",container],timeout=10,capture_output=True)
        raise


if __name__ == "__main__":
    main()
