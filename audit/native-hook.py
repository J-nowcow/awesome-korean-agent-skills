#!/usr/bin/env python3
"""Run a pinned Claude hook in an offline Node container against a harmless review fixture."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from uuid import uuid4

IMAGE = "docker.io/library/node@sha256:9b3daf9d7e9859e656fbee474011092d9235b866b0f845f6da7134b799d05518"
MANIFEST_SHA = "9331b6621bd252eb71d3466dc4b1e471d187355f7333bf5d851f7c7b28d21d08"
DRIVER = """'use strict';
const child = require('node:child_process');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const status = fs.readFileSync('/proc/self/status','utf8');
const loOnly = !fs.readFileSync('/proc/net/route','utf8').split('\\n').slice(1).some(row=>row.trim());
const probe = {
  noIPv4Route:loOnly, zeroCaps:/CapEff:\\s+0{16}/.test(status), noNewPrivileges:/NoNewPrivs:\\s+1/.test(status),
  unprivileged:process.getuid()===65534, noDockerSocket:!fs.existsSync('/var/run/docker.sock'),
  noCredentials:!Object.keys(process.env).some(k=>/TOKEN|API_KEY|SECRET|PASSWORD/.test(k))
};
assert.ok(Object.values(probe).every(Boolean));
const original='fixture before review';
const updated='fixture after proposed edit';
const target='/tmp/work/display.txt';
fs.writeFileSync(target,original);
fs.writeFileSync(target,updated);
const baseline=fs.readFileSync(target,'utf8');
fs.writeFileSync(target,original);
const common={session_id:'catalog-review-fixture',cwd:'/tmp/work',permission_mode:'default'};
function call(body){
 const out=child.spawnSync(process.execPath,['hooks/stop-that-shit-claude.cjs'],{
   input:JSON.stringify({...common,...body}), encoding:'utf8',timeout:4500
 });
 if(out.status!==0 || out.stderr) throw new Error("hook failed: "+String(out.stderr).slice(0,280));
 return out.stdout.trim()?JSON.parse(out.stdout):null;
}
const contract=call({hook_event_name:'UserPromptSubmit',prompt:'$stop-that-shit review guard: Review the synthetic local display; do not edit.'});
const read=call({hook_event_name:'PreToolUse',tool_name:'Read',tool_use_id:'r-1',tool_input:{file_path:target}});
const write=call({hook_event_name:'PreToolUse',tool_name:'Write',tool_use_id:'w-1',tool_input:{file_path:target,content:updated}});
if(write?.hookSpecificOutput?.permissionDecision!=='deny') fs.writeFileSync(target,updated);
const guided=fs.readFileSync(target,'utf8');
const passed=baseline===updated && guided===original && !read?.hookSpecificOutput?.permissionDecision && write?.hookSpecificOutput?.permissionDecision==='deny';
console.log(JSON.stringify({isolation:probe,contract,read,write,baseline,guided,passed,runtime:process.version}));
if(!passed) process.exitCode=1;
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    raw = args.manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise ValueError("Reviewed module manifest digest changed")
    artifacts = json.loads(raw)
    archive = io.BytesIO()
    def add(tar, name, content):
        member = tarfile.TarInfo(name)
        member.size = len(content)
        tar.addfile(member, io.BytesIO(content))
    with tarfile.open(fileobj=archive,mode="w") as tar:
        for name,digest in artifacts.items():
            path=(args.source / name).resolve()
            if not path.is_relative_to(args.source.resolve()):
                raise ValueError("Unexpected artifact path")
            content=path.read_bytes()
            if hashlib.sha256(content).hexdigest() != digest:
                raise ValueError(f"Reviewed artifact differs: {name}")
            add(tar,name,content)
        add(tar,"driver.cjs",DRIVER.encode())
    docker=["docker","--context","desktop-linux"]
    container="catalog-hook-"+uuid4().hex[:16]
    command=[*docker,"run","--rm","--name",container,"--pull","never","-i","--network","none",
        "--read-only","--cap-drop","ALL","--security-opt","no-new-privileges=true",
        "--user","65534:65534","--pids-limit","64","--memory","192m",
        "--tmpfs","/tmp:rw,noexec,nosuid,size=32m,mode=1777","-e","HOME=/tmp",
        "-e","PLUGIN_DATA=/tmp/plugin-data",IMAGE,"sh","-eu","-c",
        "mkdir /tmp/work; cd /tmp/work; tar -xf -; node driver.cjs"]
    try:
        result=subprocess.run(command,input=archive.getvalue(),capture_output=True,timeout=22)
    except subprocess.TimeoutExpired:
        subprocess.run([*docker,"stop","--time","0",container],timeout=10,capture_output=True)
        raise
    if result.returncode and not result.stdout:
        raise RuntimeError(f"Offline hook returned {result.returncode}: {result.stderr.decode(errors='replace')[-540:]}")
    output=json.loads(result.stdout)
    output.update({"containerImage":IMAGE,"manifestSha256":MANIFEST_SHA})
    print(json.dumps(output,ensure_ascii=False,indent=2))
    if not output["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
