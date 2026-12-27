"""Offline checks. Python 3.11+, no cluster access."""
from collections import Counter
from pathlib import Path
import json

assert __debug__
root = Path(__file__).resolve().parent
base = root / 'results'
rack = 'topology.kubernetes.io/rack'
host = 'kubernetes.io/hostname'

def read(case, stage):
    return json.loads((base/case/(stage+'.json')).read_text())

def objects(case, stage, kind):
    return [x for x in read(case,stage)['items'] if x['kind']==kind]

def one(case, stage, kind):
    obj, = objects(case,stage,kind)
    return obj

def workloads(case, stage):
    return [x for x in objects(case,stage,'Workload') if x['apiVersion'].startswith('kueue.')]

def work(case, stage):
    w, = workloads(case,stage)
    return w

def pods(case, stage):
    return [x for x in objects(case,stage,'Pod') if x['metadata']['name'].startswith('demo-') and not x['metadata'].get('deletionTimestamp')]

def phases(case, stage, **expected):
    got = Counter(x['status']['phase'] for x in pods(case,stage))
    assert got == Counter(expected), (case,stage,got)

def cond(x, name, status='True'):
    return next((c['reason'] for c in x.get('status',{}).get('conditions',[]) if c['type']==name and c['status']==status),None)

def usage(case, stage, queue, cpu):
    cq, = [x for x in objects(case,stage,'ClusterQueue') if x['metadata']['name']==queue]
    for key in ('flavorsUsage','flavorsReservation'):
        assert cq['status'][key][0]['resources'][0]['total']==cpu, (case,stage,key)

def minimum(case, stage):
    return one(case,stage,'PodGroup')['spec']['schedulingPolicy']['gang']['minCount']

def uid(x):
    return x['metadata']['uid']

def active_ids(case, stage):
    return {uid(x) for x in pods(case,stage) if x['status']['phase']=='Running'}

for mode in ('default','default2','default3','unmanaged','unmanaged2','unmanaged3','low','plain'):
    case='grow-'+mode
    phases(case,'done',Succeeded=1,Running=1)
    before,after = [one(case,t,'Job') for t in ('done','later')]
    assert uid(before)==uid(after)
    for x,n in ((before,2),(after,4)):
        assert x['spec']['parallelism']==x['spec']['completions']==n
        assert x['status']['completedIndexes']=='0'
    if mode.startswith('unmanaged'):
        assert not workloads(case,'later')
        assert active_ids(case,'done')==active_ids(case,'later')
        assert uid(one(case,'done','PodGroup'))==uid(one(case,'later','PodGroup'))
        assert minimum(case,'later')==4
        phases(case,'later',Succeeded=1,Running=1,Pending=2)
    else:
        assert uid(work(case,'done'))!=uid(work(case,'later'))
        assert cond(work(case,'later'),'Admitted')
        assert not active_ids(case,'done').intersection(uid(x) for x in pods(case,'later'))
        usage(case,'later','ex-'+mode,'400m')
        if mode.startswith('default'):
            assert uid(one(case,'done','PodGroup'))!=uid(one(case,'later','PodGroup'))
            assert minimum(case,'later')==4
            phases(case,'later',Succeeded=1,Pending=3)
        else:
            if mode=='low':assert minimum(case,'later')==2
            else:assert not objects(case,'later','PodGroup')
            phases(case,'later',Succeeded=1,Running=3)
print('Growth after index 0 completed: 3 managed, 3 unmanaged and 2 controls checked.')
assert 'admission' not in work('stagger','limited')['status']
assert work('stagger','limited')['spec']['podSets'][0]['count']==3
phases('stagger','limited')
phases('stagger','start',Running=3)
for n in range(1,4):
    t='step'+str(n)
    phases('stagger',t,Succeeded=n,Running=3-n)
    usage('stagger',t,'ex-stagger','300m' if n<3 else '0')
assert cond(work('stagger','step3'),'Finished')
print('Staggered completion after full admission checked.')
for case,key in [('6d-split','required'),('6f-split','preferred'),('split-no-was','required')]:
    w=work(case,'check')
    assert w['spec']['podSets'][0]['topologyRequest'][key]=='topology.kubernetes.io/block'
    assert cond(w,'Admitted')
    usage(case,'check','swap','6')
    layout=read(case,'layout')
    hosts=[p['spec']['nodeSelector'][host] for p in pods(case,'check')]
    assert all(read(case,'eligible')[x]=='yes' for x in hosts)
    assert Counter(layout[x][rack] for x in hosts)=={'r1':2,'r2':2}
    pg=one(case,'check','PodGroup')['spec']
    if case=='split-no-was':
        assert not pg.get('schedulingConstraints')
        phases(case,'check',Running=4)
    else:
        assert pg['schedulingConstraints']['topology']==[{'key':rack}]
        assert all(not p['spec'].get('schedulingGates') for p in pods(case,'check'))
        assert any(e['reason']=='FailedScheduling' for e in read(case,'events'))
        phases(case,'check',Pending=4)
assert 'admission' not in work('split-rack','check')['status']
usage('split-rack','check','swap','0')
phases('split-rack','check')
print('Two forced splits and both controls checked.')
assert cond(work('split-rack','check'),'QuotaReserved','False')=='TopologyPlacementFailed'
case='3-after-gap'
node=read(case,'node-down')['node']
assert any(t['key']=='node.kubernetes.io/unreachable' for t in read(case,'node-down')['taints'])
assert any(t['type']=='Ready' and t['status']=='True' for t in read(case,'node-back')['conditions'])
assert read(case,'barrier')['spec']['hard']['count/pods']=='0'
phases(case,'done',Running=2,Succeeded=1)
phases(case,'gap',Running=1,Succeeded=1)
def at_index(stage, index):
    p,=[p for p in pods(case,stage) if p['metadata']['labels']['batch.kubernetes.io/job-completion-index']==index]
    return p
old=at_index('done','1')
new=at_index('late','1')
assert old['spec']['nodeName']==node and uid(old)!=uid(new)
assert all(uid(x) not in (uid(old),uid(new)) for x in objects(case,'gap','Pod'))
order=read(case,'index1-watch')
deleted=next(i for i,x in enumerate(order) if x[0]=='DELETED' and x[2]==uid(old))
added=next(i for i,x in enumerate(order) if x[0]=='ADDED' and x[2]==uid(new))
assert deleted < added
for stage in ('late','back'):
    phases(case,stage,Succeeded=1,Running=1,Pending=1)
    p=at_index(stage,'1')
    assert p['status']['phase']=='Pending' and not p['spec'].get('schedulingGates')
    assert p['spec']['nodeSelector'][host]!=node
    assert cond(p,'PodScheduled','False')=='SchedulingGated'
    assert uid(at_index(stage,'2'))==uid(at_index('done','2'))
    assert minimum(case,stage)==3
    usage(case,stage,'swap','4500m')
print('Controlled outage: lost Pod DELETED before replacement ADDED, 1 pending after worker returned.')
assert cond(work('stagger','limited'),'QuotaReserved','False')=='ExceedsMaxQuota'
assert not work('stagger','limited')['spec']['podSets'][0].get('minCount')
for case in ['grow-default','grow-unmanaged','grow-plain','grow-low','grow-default2','grow-default3','grow-unmanaged2','grow-unmanaged3']:
    assert 'patched' in (base/case/'patch.txt').read_text()
    assert cond(one(case,'later','Job'),'Failed') is None
for family in ('control','policy','timeout'):
    for mode,n in [('single',1),('all',4)]:
        case='7b-'+family+'-'+mode
        phases(case,'start',Running=4)
        assert cond(work(case,'start'),'PodsReady')
        victims={e['involvedObject']['uid'] for e in read(case,'events') if e['reason']=='Preempted'}
        assert len(victims)==n and victims==active_ids(case,'start')-active_ids(case,'pressure'),case
        assert any(x['metadata']['name']=='intruder' and x['status']['phase']=='Running' for x in objects(case,'pressure','Pod'))
        j=one(case,'pressure','Job')
        policy=j['spec'].get('podFailurePolicy',{}).get('rules',[])
        if family=='policy':
            assert policy[0]['action']=='Ignore' and policy[0]['onPodConditions'][0]['type']=='DisruptionTarget'
        else:assert not policy
        assert j['status'].get('failed',0)==(0 if family=='policy' else n),case
        usage(case,'pressure','ex-'+family+'-'+mode,'6')
        phases(case,'end',Running=4)
        assert cond(work(case,'end'),'Admitted')
        if family=='timeout':
            assert cond(work(case,'pressure'),'PodsReady','False')=='WaitForRecovery'
            assert cond(work(case,'held'),'Evicted')=='PodsReadyTimeout'
            assert not work(case,'held')['status'].get('admission')
            assert cond(work(case,'end'),'PodsReady')
            assert uid(work(case,'start'))==uid(work(case,'end'))
print('Two disruption modes under default, ignore and timeout configurations checked.')
from datetime import datetime
for family,mode,seconds in [('control','single',10),('policy','single',10),('control','all',80),('policy','all',81)]:
    case='7b-'+family+'-'+mode
    created=lambda x:datetime.fromisoformat(x['metadata']['creationTimestamp'])
    intruder,=[p for p in objects(case,'pressure','Pod') if p['metadata']['name']=='intruder']
    assert (max(map(created,pods(case,'end')))-created(intruder)).total_seconds()==seconds
    assert one(case,'end','Job')['status'].get('failed',0)==one(case,'pressure','Job')['status'].get('failed',0)
timeout_cfg=(root/'timeout.actual').read_text()
assert '  recoveryTimeout: 14s' in timeout_cfg and '  timeout: 45s' in timeout_cfg
for mode in ('single','all'):
    case='7b-timeout-'+mode
    history=read(case,'transitions')
    lost_time=next(x['conditions']['PodsReady'][2] for x in history if x['conditions']['PodsReady'][1]=='WaitForRecovery')
    evicted=next(x['conditions']['Evicted'][2] for x in history if x['conditions'].get('Evicted',[''])[0]=='True')
    assert (datetime.fromisoformat(evicted)-datetime.fromisoformat(lost_time)).total_seconds()==14
    usage(case,'released','ex-timeout-'+mode,'0')
    usage(case,'end','ex-timeout-'+mode,'6')
    assert one(case,'held','JobSet')['spec']['suspend']
case='7b-timeout-all'
assert cond(work(case,'obs-1'),'PodsReady','False')=='WaitForStart'
assert cond(work(case,'obs-1'),'Admitted')
assert not pods(case,'obs-1')
assert cond(work(case,'obs-7'),'Evicted')=='PodsReadyTimeout'
assert work(case,'obs-7')['status']['requeueState']['count']==2
first=next(x['lastTransitionTime'] for x in work(case,'obs-1')['status']['conditions'] if x['type']=='Admitted')
second=next(x['lastTransitionTime'] for x in work(case,'obs-7')['status']['conditions'] if x['type']=='Evicted')
assert (datetime.fromisoformat(second)-datetime.fromisoformat(first)).total_seconds()==45
print('14s recovery deadline for both, second eviction after 45s startup wait for group.')
gates=json.loads((root/'shallow.gates.json').read_text())['featureGates']
assert gates['SchedulerLibraryIntegration'] and not gates['SchedulerLibraryDeepIntegration']
cfg=(root/'shallow.actual').read_text()
assert '  SchedulerLibraryIntegration: true' in cfg
assert '  SchedulerLibraryDeepIntegration: false' in cfg
planner='kueue.x-k8s.io/scheduling-assignment-planner'
assert planner not in json.loads((root/'shallow.queue.json').read_text())['metadata'].get('annotations',{})
for case in ('shallow-9a','shallow-6b','shallow-initial','shallow-9b','shallow-pin','shallow-initial-pin'):
    cq,=[x for x in objects(case,'check','ClusterQueue') if x['metadata']['name']=='swap']
    assert planner not in cq['metadata'].get('annotations',{})
    assert cond(work(case,'check'),'Admitted')
    usage(case,'check','swap','6')
    key='preferred' if case=='shallow-9a' else 'required'
    assert work(case,'check')['spec']['podSets'][0]['topologyRequest'][key]==rack
    layout=read(case,'layout')
    selected=[layout[p['spec']['nodeSelector'][host]] for p in pods(case,'check')]
    assert len({s[rack] for s in selected})==1
    print(case,sorted({s[rack] for s in selected}),sorted({s['example.com/x-group'] for s in selected}),len(active_ids(case,'check')))
    if case=='shallow-initial':
        assert {s['example.com/x-group'] for s in selected}=={'ga','gb'}
        phases(case,'late',Pending=4)
        assert any(e['reason']=='FailedScheduling' for e in read(case,'events'))
    else:
        phases(case,'check',Running=4)
        if case in ('shallow-initial-pin','shallow-pin','shallow-9b'):
            assert {s['example.com/x-group'] for s in selected}=={'ga'}
assert read('shallow-initial','layout')==read('shallow-initial-pin','layout')
assert read('shallow-9b','layout')==read('shallow-pin','layout')
assert len(list(base.glob('*/events.json')))==len(list(base.iterdir()))==26
assert not list(base.glob('*/error.txt'))
print('26 result directories, including controls and repeats. All assertions passed.')
