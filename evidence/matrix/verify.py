from pathlib import Path
import json
assert __debug__
root=Path('results')
def read(s):
 return json.loads((root/case/(s+'.json')).read_text())
def objects(s,t,p=''):
 return [x for x in read(s)['items'] if x['kind']==t and x['metadata']['name'].startswith(p)]
def single(s,t,p=''):
 x,=objects(s,t,p);return x
def ids(s,ph='Running',p='demo-'):
 return {x['metadata']['uid'] for x in objects(s,'Pod',p) if x['status']['phase']==ph}
def w(s):return single(s,'Workload','jobset-demo-')
def assignment(s):
 return [a['count'] for a in w(s)['status'].get('admission',{}).get('podSetAssignments',[])]
def charge(s,q='training'):
 return single(s,'ClusterQueue',q)['status']['flavorsUsage'][0]['resources'][0]['total']
def group(s):return sorted(a['spec']['schedulingPolicy'].get('gang',{}).get('minCount',0) for a in objects(s,'PodGroup','demo-'))
def uid(x):return x['metadata']['uid']
def cond(x,t):
 return next((c['reason'] for c in x.get('status',{}).get('conditions',[]) if c['type']==t and c['status']=='True'),None)
def check(msg):print(case,msg)
for case in sorted(x.name for x in root.glob('reject-*')):
 msg=(root/case/'create.txt').read_text()
 assert 'is invalid' in msg
 check(msg[:100])
case='partial'
assert assignment('half')==[] and charge('half')=='0' and not objects('half','Pod') and 'minCount' not in w('half')['spec']['podSets'][0]
assert assignment('full')==[4] and group('full')==[2] and len(ids('full'))==4
check('quota 200m blocks, 400m admits full count despite minCount 2')
for case in ['scale','scaleexplicit','scaleplain']:
 a,b,c=[ids(s) for s in ['start','size4','size2']]
 assert [len(a),len(b),len(c)]==[2,4,2]
 assert group('size4')==([2] if case=='scaleexplicit' else [4]) and group('size2')==[2]
 if case=='scaleplain':
  assert a<=b and c<=b and not objects('size4','Workload','jobset-demo-')
 else:
  assert not a&b and not b&c
  assert [charge(s) for s in ('start','size4','size2')]==['200m','400m','200m']
  assert len({uid(w(s)) for s in ('start','size4','size2')})==3
  assert any(e['reason']=='DeletedWorkload' for e in read('events'))
 if case=='scaleexplicit': assert 'cannot exceed' in (root/case/'patch1.txt').read_text()
 check('original Pods retained on up/down = %d/%d'%(len(a&b),len(b&c)))
case='sequence'
assert charge('stage1')=='400m' and len(ids('stage1'))==2 and assignment('stage1')==[2,2]
assert charge('stage2')=='200m' and len(ids('stage2',p='demo-tail-'))==2 and len(ids('waiter',p='waiter-'))==1
check('sequential execution, quota 400m -> 200m, waiter running')
for case in ('over','no-was'):
 assert not ids('start')&ids('full') and len(ids('full'))==4
 if case=='over':
  assert not objects('after','Pod') and single('after','JobSet')['spec']['suspend'] and charge('after')=='0'
 else:assert not group('start') and not group('full')
 check('resize restarts original pods')
for case in ('prio-different','prio-plain','prio-same','prio-without'):
 u=uid(single('check','JobSet'))
 errors=[e for e in objects('check','Event') if e.get('involvedObject',{}).get('uid')==u and e['reason']=='SchedulingObjectsReconcileFailed' and 'detected multiple priority configurations' in e['message']]
 if case in ('prio-different','prio-plain'):
  assert errors and not objects('check','Pod') and not group('check')
  if case=='prio-different':
   assert charge('waiting','matrixpriority')=='400m' and cond(w('waiting'),'Admitted')
   wt=single('waiting','Workload','job-waiter-')
   assert any(c['reason']=='WaitingForQuota' for c in wt['status']['conditions'])
   assert uid(wt)==uid(single('release','Workload','job-waiter-')) and len(ids('release',p='waiter-'))==1
  else:assert not objects('check','Workload','jobset-demo-')
 else:assert not errors and len(ids('check'))==4
 check('priority mismatch blocked' if errors else '4 Pods running')
for case in ['separate','role','indexed','edit']:
 assert not group('inactive') and charge('inactive')=='0'
 assert len(ids('late','Succeeded'))==1
 assert assignment('late')==([4] if case=='indexed' else [3])
 blocked=case in ('role','indexed')
 assert len(ids('late','Pending' if blocked else 'Running'))==3
 check(str((group('late'),assignment('late'),charge('late'),blocked)))
for case in ['swap','swapdone']:
 s='late' if case=='swapdone' else 'replacement'
 assert uid(w('start'))==uid(w(s)) and uid(single('start','PodGroup'))==uid(single(s,'PodGroup'))
 assert group(s)==[4] and cond(w(s),'Admitted')
 old=read('loss')['node']
 assert old in str(w('start')['status']['admission']) 
 new=[p for p in objects(s,'Pod') if p['status']['phase']!='Succeeded']
 assert all(p['spec']['nodeSelector']['kubernetes.io/hostname']!=old and not p['spec'].get('schedulingGates') for p in new)
 if case=='swap':assert len(ids(s))==4
 else:assert len(ids(s,'Pending'))==2 and charge(s,'swap')=='200m'
 check('same Workload and PodGroup, %d running, %d pending'%(len(ids(s)),len(ids(s,'Pending'))))
for case,n in (('victim-single',1),('victim-all',4),('victim-limit',4)):
 assert len(ids('running'))==4 and len(ids('held'))==4-n
 assert len(ids('held',p='intruder'))==1
 assert len([e for e in read('events') if e['reason']=='Preempted' and e['involvedObject'].get('uid') in ids('running')])==n
 assert single('held','Job','demo-')['status']['failed']==n
 if case=='victim-limit':
  assert cond(single('held','Job','demo-'),'Failed')=='BackoffLimitExceeded'
  assert cond(single('held','JobSet'),'Failed')=='FailedJobs'
  assert charge('held')=='100m' and len(ids('held',p='waiter-'))==1
 else:
  assert charge('held')=='2' and cond(w('held'),'Admitted') and not cond(w('held'),'Preempted')
  assert not ids('held',p='waiter-') and any(c['reason']=='WaitingForQuota' for c in single('held','Workload','job-waiter-')['status']['conditions'])
  if n==1:assert len(ids('after'))==4
 check(f'scheduler preempted {n}, child Job failed count {n}')
case='priority'
assert cond(w('started'),'Admitted') and charge('started')=='400m' and not objects('started','Pod')
assert any('detected multiple priority configurations' in e['message'] for e in read('events'))
check('default and explicit priorities blocked')
case='swap-basic'
assert len(ids('replacement'))==1 and len(ids('replacement','Succeeded'))==1 and group('replacement')==[0]
assert len({p['spec']['nodeName'] for p in objects('replacement','Pod')})==2
check('basic replacement runs')
case='swap-gang'
assert group('before')==[2] and group('after')==[1]
assert uid(single('before','PodGroup'))==uid(single('after','PodGroup'))
assert len(ids('before','Pending'))==1 and ids('before','Pending')==ids('after')
assert w('before')['status']['admission']==w('after')['status']['admission']
assert charge('before','swap')==charge('after','swap')=='100m'
assert len({p['spec']['nodeName'] for p in objects('after','Pod')})==2
check('same pending Pod runs on other node when minCount changes 2 -> 1')
