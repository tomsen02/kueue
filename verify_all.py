"""Read local evidence for the JobSet compatibility study."""
import json
import re
from pathlib import Path
import subprocess
import sys

if not __debug__:
    raise SystemExit("Run Python without -O")
root = Path(__file__).resolve().parent
evidence = root / "evidence"
for archive in ("racks", "lifecycle", "resume", "matrix", "extended", "final"):
    run = subprocess.run([sys.executable, "-I", "verify.py"], cwd=evidence/archive,
                         check=True, capture_output=True, text=True)
    print(archive, "OK", run.stdout.splitlines()[-1])
for md in root.glob("*.md"):
    for target in re.findall(r'\]\(([^)]+)\)', md.read_text()):
        if not target.startswith("https://"):
            assert (md.parent / target).exists(), (md, target)

cases = (root/"CASES.md").read_text()
topics = re.findall(r'^\| T(\d+) ·', cases, re.M)
assert topics == list(map(str, range(1, 11)))
rows = re.findall(r'^\| (\d[\w-]*) \| (Boundary|Extension|Analogue) \| (.*)$', cases, re.M)
baseline = """1a 1a-eqp 1a-control 1b 2 2-explicit 3 3-after 4 5 6-off 6a 6b 6c
6c-2 6d 6e 6f 7a 7b-single 7b-all 8a 8b 8c 8d 9a 9b""".split()
assert sorted(row[0] for row in rows) == sorted(baseline)
assert {i for i,k,_ in rows if k=='Boundary'}==set('1a 1a-eqp 1a-control 1b 2 2-explicit 8c'.split())
assert [i for i,k,_ in rows if k=='Extension']==['9b']
assert all('](evidence/' in body for _,_,body in rows)

def items(path,kind):
    data=json.loads((evidence/path).read_text())
    return [i for i in data['items'] if i['kind']==kind]

def workload(path):
    obj,=[w for w in items(path,'Workload') if w['apiVersion'].startswith('kueue.') and w['metadata']['name'].startswith('jobset-')]
    return obj

rack="topology.kubernetes.io/rack"
whole='racks/results/whole-1/check.json'
roles='racks/results/roles-1/check.json'
assert not workload(whole)['spec']['podSets'][0]['topologyRequest'].get('required')
assert [x['topologyRequest']['required'] for x in workload(roles)['spec']['podSets']]==[rack,rack]
by_role={}
for p in items(roles,'Pod'):
    r=p['metadata']['labels']['jobset.sigs.k8s.io/replicatedjob-name']
    by_role.setdefault(r,[]).append(p['spec']['nodeSelector']['kubernetes.io/hostname'])
assert len(by_role)==2 and all(len(h)==2 and len(set(h))==1 for h in by_role.values())
assert len({h[0] for h in by_role.values()})==2
for c in ('8a','8d','timed'):
    path='extended/results/'+c+('/waiting.json' if c=='timed' else '/late.json')
    pending=[p for p in items(path,'Pod') if p['status']['phase']=='Pending']
    assert len(pending)==3
    assert not any(x['type']=='PodScheduled' for p in pending for x in p['status'].get('conditions',[]))
for stage,expected in [('stage1',400),('stage2',200)]:
    w=workload('matrix/results/sequence/'+stage+'.json')
    assert sum(int(ps['resourceUsage']['cpu'].removesuffix('m')) for ps in w['status']['admission']['podSetAssignments'])==400
    cq,=items('matrix/results/sequence/'+stage+'.json','ClusterQueue')
    for field in ['flavorsUsage','flavorsReservation']:
        assert cq['status'][field][0]['resources'][0]['total']==str(expected)+'m'
    assert sum(x['count'] for x in w['status'].get('reclaimablePods',[]))==(400-expected)//100
for name in ('1a','1a-eqp','1a-control','1b','8c'):
    obj=json.loads((evidence/'extended/results'/name/'input.json').read_text())
    assert obj['metadata']['annotations']['kueue.x-k8s.io/job-min-parallelism']=='2'
print("10 topics, 27 distinct Job IDs, all local references and additional cross-checks OK")
