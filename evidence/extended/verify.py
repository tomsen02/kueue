from pathlib import Path
import json
from datetime import datetime
from collections import Counter
assert __debug__
root=Path('results')
verified=set()
def check(*args):
 assert case not in verified
 verified.add(case)
 print(case,*args)
def read(s):return json.loads((root/case/(s+'.json')).read_text())
def objs(s,t,p=''):return [i for i in read(s)['items'] if i['kind']==t and i['metadata']['name'].startswith(p)]
def one(s,t,p=''):
 x,=objs(s,t,p);return x
def uid(o):return o['metadata']['uid']
def wl(s):return one(s,'Workload','jobset-demo-')
def conditions(o):return {c['type']:(c['status'],c['reason']) for c in o.get('status',{}).get('conditions',[])}
def wreason(s,t):return conditions(wl(s))[t][1]
def job(s):return one(s,'Job','demo-')
def pg(s):return one(s,'PodGroup','demo-')
def cpu(s):return wl(s)['status']['admission']['podSetAssignments'][0]['resourceUsage']['cpu']
def ids(s,phase='Running',prefix='demo-'):return {uid(p) for p in objs(s,'Pod',prefix) if p['status']['phase']==phase}
def running(s):return len(ids(s))
def nodes(s):return {p['spec']['nodeName'] for p in objs(s,'Pod','demo-') if p['status']['phase']=='Running'}
def elapsed(s,t):return round((datetime.fromisoformat(read(t)['at'])-datetime.fromisoformat(read(s)['at'])).total_seconds(),1)
def current(s):return [p['spec']['nodeSelector']['kubernetes.io/hostname'] for p in objs(s,'Pod','demo-')]
def lbl(s,key):return {read('layout')[n][key] for n in s}
def minimum(s):return pg(s)['spec']['schedulingPolicy']['gang']['minCount']
def charge(s,queue):
 cq=one(s,'ClusterQueue',queue)
 return next(a['total'] for f in cq['status']['flavorsUsage'] for a in f['resources'] if a['name']=='cpu')
rack='topology.kubernetes.io/rack';g='example.com/x-group'
for case in ('1a','1a-eqp','1a-control','1b'):
 assert conditions(wl('half'))['QuotaReserved']==('False','ExceedsMaxQuota')
 assert not objs('half','Pod') and 'minCount' not in wl('half')['spec']['podSets'][0]
 assert cpu('full')=='300m' and len(ids('end','Succeeded'))==3 and conditions(one('end','JobSet'))['Completed'][0]=='True'
 check('0/3 at 200m, 3/3 completed at 300m')
for case in ('2','2-explicit'):
 assert 'elastic job is not supported' in (root/case/'create.txt').read_text()
 check('elastic-job annotation rejected by webhook')
for case in ('6a','6b','6c-2-pin','6c-2-reverse','6d','6e','6f'):
 assert running('check')==4 and len(nodes('check'))==2 and len(lbl(nodes('check'),rack))==1
 if '6c' in case:assert len(lbl(nodes('check'),g))==1
 check('running',sorted(nodes('check')))
for case in ('6c','6c-2'):
 assert len(ids('late','Pending'))==4 and cpu('late')=='6'
 nn=current('late');assert len(set(nn))==2 and len(lbl(nn,rack))==1 and len(lbl(nn,g))==2
 assert all(not x['spec'].get('schedulingGates') for x in objs('late','Pod'))
 assert pg('late')['spec']['schedulingConstraints']['topology'][0]['key']==g
 if case=='6c-2':
  assert read('layout')==json.loads((root/'6c-2-pin/layout.json').read_text())
  assert sum(1 for a in read('layout').values() if a[rack]=='r2' and a[g]=='ga')==2
 check('4 pending, two group values, rack',lbl(nn,rack))
for case in ('6c-2-plain','6c-control'):
 assert running('check')==4 and len(lbl(nodes('check'),g))==1
 check('running without TAS')
for case in ['7a-all','7a-single']:
 assert running('start')==running('resumed')==4
 assert conditions(wl('interrupted'))['Evicted']==('True','Preempted') and not objs('interrupted','PodGroup','demo-')
 assert uid(wl('start'))==uid(wl('resumed')) and uid(pg('start'))!=uid(pg('resumed'))
 check('Kueue preemption recovered')
case='7b-twice'
assert job('start')['spec']['backoffLimit']==6 and job('pressure1')['status']['failed']==4 and running('recovered')==4
assert job('final')['status']['failed']==8 and conditions(job('final'))['Failed']==('True','BackoffLimitExceeded')
assert conditions(one('final','JobSet'))['Failed'][0]=='True' and charge('final','ex-budget')=='0'
assert {e['involvedObject']['uid'] for e in read('events') if e['reason']=='Preempted'}==ids('start')|ids('recovered')
check('failures 4 then 8, snapshot gap',elapsed('pressure1','recovered'),'s')
for case in ('8a','8d'):
 assert not objs('late','PodGroup') and len(ids('late','Pending'))==3 and cpu('late')=='300m'
 assert all(p['spec']['schedulingGroup']['podGroupName']=='own' for p in objs('late','Pod'))
 if case=='8d':assert 'gang' in job('late')['spec']['scheduling']['schedulingPolicy']
 check('3 pending, missing group')
case='8b'
assert running('late')==3 and one('late','PodGroup')['metadata']['name']=='own';check('3 running')
case='8c'
assert not objs('late','Pod') and running('full')==3;check('only runs with full quota')
for case in ('explicit3','explicit4'):
 assert minimum('resumed')==int(case[-1]) and len(ids('resumed','Succeeded'))==1 and cpu('resumed')=='400m'
 assert len(ids('resumed','Running' if case=='explicit3' else 'Pending'))==3
 check('running after resume',running('resumed'))
case='multi'
assert running('start')==3 and sorted(p['spec']['schedulingPolicy']['gang']['minCount'] for p in objs('start','PodGroup'))==[1,2]
check('two subgroups')
case='ready'
assert running('start')==2;check('Ready dependency')
case='failure'
assert one('restart','JobSet')['status']['restarts']==1 and running('restart')==2
check('one successful restart')
for case in ('subgroup-0','subgroup-1'):
 victims={e['involvedObject']['uid'] for e in read('events') if e['reason']=='Preempted'}
 assert victims==ids('start')-ids('held') and len(victims)==(2 if case=='subgroup-0' else 1)
 assert running('after')==3
 check('preempted',len(victims),'recovered')
case='dra-one'
assert 'example.com/gpu' in str(wl('late')['status']) and wreason('late','QuotaReserved')=='ExceedsMaxQuota'
check('one unit blocked')
for case in ('dra-two','dra-control'):
 refs={s['resourceClaimName'] for p in objs('late','Pod') for s in p['status']['resourceClaimStatuses']}
 assert len(refs)==(1 if case=='dra-two' else 2) and refs=={x['metadata']['name'] for x in read('claims')}
 assert wl('late')['status']['admission']['podSetAssignments'][0]['resourceUsage']['example.com/gpu']=='2'
 check('quota 2, generated claims',len(refs))
for case in ('3-one','3-rack','3-none'):
 assert running('start')==running('unblocked')==2 and uid(wl('start'))==uid(wl('unblocked'))
 if case=='3-none':
  assert wreason('later','Evicted')=='NodeFailures' and charge('later','swap')=='0' and not objs('later','Pod','demo-')
 else:
  assert running('observed')==2 and not nodes('observed').intersection(read('tainted'))
  assert (lbl(nodes('start'),rack)==lbl(nodes('observed'),rack))==(case=='3-one')
 check('NoExecute',nodes('start'),nodes('observed'),nodes('unblocked'))
case='timed'
assert wreason('waiting','QuotaReserved')=='QuotaReserved' and not ids('waiting','Running','waiter-')
assert len(ids('timeout','Running','waiter-'))==1
for i,t in enumerate(('timeout','again'),1):
 assert conditions(wl(t))['Evicted']==('True','PodsReadyTimeout') and wl(t)['status']['requeueState']['count']==i
 assert not wl(t)['status'].get('admission')
for t in ['waiting','retry','later']:
 assert minimum(t)==4 and len(ids(t,'Pending'))==3 and cpu(t)=='300m' and uid(wl(t))==uid(wl('done'))
assert len({uid(pg(t)) for t in ['waiting','retry','later']})==3
check('two timeout cycles, waiter ran')
for case in ('native-9a','native-9b','native-9b-pin','native-9-same'):
 if case=='native-9b':
  assert len(ids('late','Pending'))==4 and cpu('late')=='6' and len(lbl(current('late'),g))==2
  assert read('input')==json.loads((root/'6c-2/input.json').read_text())
 else:
  assert running('check')==4 and len(lbl(nodes('check'),rack))==1
  if case=='native-9b-pin':assert len(lbl(nodes('check'),g))==1
 check('native planner, running',running('check'))
for case in ('7b-spread-single','7b-spread-all'):
 assert len(nodes('start'))==2 and running('start')==running('recovered')==4
 victims={e['involvedObject']['uid'] for e in read('events') if e['reason']=='Preempted'}
 assert victims==ids('start')-ids('pressure') and len(victims)==(4 if case.endswith('all') else 1)
 assert job('pressure')['status']['failed']==len(victims) and cpu('pressure')=='6'
 check('preempted',len(victims),'recovered')
case='3-stop'
assert any(t['key']=='node.kubernetes.io/unreachable' for t in read('node-down')['taints'])
assert read('node-down')['node'] in nodes('start') and running('back')==2 and nodes('back').isdisjoint(nodes('start'))
assert len([p for p in objs('downlater','Pod') if not p['metadata'].get('deletionTimestamp') and p['status']['phase']=='Running' and p['spec']['nodeName'] not in nodes('start')])==2
check('two live replacements during worker outage')
case='6-on'
assert len(ids('late','Pending'))==4 and pg('late')['spec']['schedulingConstraints']['topology'][0]['key']==rack
check('native group cannot span racks')
case='3-after-stop'
def live(t):return [p for p in objs(t,'Pod','demo-') if p['status']['phase']=='Running' and not p['metadata'].get('deletionTimestamp')]
assert len(ids('done','Succeeded'))==1 and running('done')==2
assert any(t['key']=='node.kubernetes.io/unreachable' for t in read('node-down')['taints'])
assert len(live('downlater'))==2 and not any(p['spec']['nodeName']==read('node-down')['node'] for p in live('downlater'))
assert len({uid(p) for p in live('downlater')}&ids('done'))==1
assert uid(pg('done'))==uid(pg('downlater')) and minimum('downlater')==3 and job('back')['status']['completedIndexes']=='0'
assert running('back')==2
check('one surviving Pod, one replaced while node unreachable')
planner='kueue.x-k8s.io/scheduling-assignment-planner'
for key in ('SchedulerLibraryIntegration','SchedulerLibraryDeepIntegration','GenericWorkload','CompositePodGroup','TopologyAwareWorkloadScheduling'):
 assert key+': true' in Path('effective-full.txt').read_text()
for case in ('9a','9b','9b-pin','9-same'):
 assert one('check','ClusterQueue','swap')['metadata']['annotations'][planner]=='KubeSchedulerDeepIntegration'
 assert read('input')==json.loads((root/('native-'+case)/'input.json').read_text())
case='9a'
assert any(e['reason']=='AssignmentError' and 'PreferredTopologyNotSupported' in e['message'] for e in read('events'))
assert not wl('late')['status'].get('admission') and not objs('late','Pod') and charge('late','swap')=='0'
check('preferred topology unsupported')
for case in ('9b','9b-pin','9-same'):
 assert running('check')==4 and len(lbl(nodes('check'),rack))==1 and cpu('check')=='6'
 if case!='9-same':assert len(lbl(nodes('check'),g))==1
 check('4 running, rack',lbl(nodes('check'),rack))
case='9a-direct'
assert 'created (server dry run)' in (root/case/'create.txt').read_text() and read('input')['spec']['podSets'][0]['topologyRequest']['preferred']==rack
check('direct preferred Workload passed dry-run validation')
for case in ('3-del-one','3-del-both'):
 assert job('later')['status']['failed']==len(read('deletions')) and len(ids('done','Succeeded'))==1
 check('early snapshot only, deleted',len(read('deletions')))
for case in ('9b-reverse','9b-impossible','9b-repeat','9b-reverse-pin'):
 assert one('check','ClusterQueue','swap')['metadata']['annotations'][planner]=='KubeSchedulerDeepIntegration'
 if case in ('9b-reverse','9b-impossible'):
  assert cpu('late')==charge('late','swap')=='6' and len(ids('late','Pending'))==4
  assert lbl(current('late'),rack)=={'r2'} and len(lbl(current('late'),g))==2
  assert all(not p['spec'].get('schedulingGates') for p in objs('late','Pod'))
  assert any(e['reason']=='FailedScheduling' and 'minCount' in e['message'] for e in read('events'))
 else:
  assert running('check')==4 and len(lbl(nodes('check'),g))==1
  if case=='9b-reverse-pin':
   assert read('layout')==json.loads((root/'9b-reverse/layout.json').read_text()) and lbl(nodes('check'),rack)=={'r1'}
   x=read('input');del x['spec']['replicatedJobs'][0]['template']['spec']['template']['spec']['nodeSelector']
   assert x==json.loads((root/'9b-reverse/input.json').read_text())
 check('deep assignment, running',running('check'))
for case,n in [('3-wait-one',1),('3-wait-both',2)]:
 assert len(read('deletions'))==n and running('done')==2
 assert uid(pg('done'))==uid(pg('final')) and minimum('final')==3 and cpu('final')=='4500m'
 assert running('final')==2-n and len(ids('final','Pending'))==n
 assert all(not p['spec'].get('schedulingGates') for p in objs('final','Pod'))
 assert read('input')==json.loads((root/'3-after-stop/input.json').read_text())
 check(n,'pending at final snapshot',elapsed('done','final'),'s after done')
case='6-off'
assert read('input')==json.loads((root/'6-on/input.json').read_text())
assert read('layout')==json.loads((root/'6-on/layout.json').read_text())
assert 'TopologyAwareWorkloadScheduling=true' in Path('onflags.txt').read_text()
assert Path('onflags.txt').read_text().replace('TopologyAwareWorkloadScheduling=true','TopologyAwareWorkloadScheduling=false')==Path('offflags.txt').read_text()
assert running('late')==4 and len(lbl(nodes('late'),rack))==2 and not pg('late')['spec'].get('schedulingConstraints')
assert one('late','JobSet')['spec']['scheduling']['schedulingConstraints']['topology'][0]['key']==rack
assert not [e for e in read('events') if e['type']=='Warning']
check('gate disabled, 4 running across two racks without PodGroup constraint')
assert not list(root.glob('*/error.txt'))
assert {x.name for x in root.iterdir() if x.is_dir()}==verified
for name in sorted(verified):
 for fn in ['input.json','create.txt','events.json']:
  assert (root/name/fn).is_file(),(name,fn)
print('Checked',len(verified),'result directories including controls and dry runs.')
