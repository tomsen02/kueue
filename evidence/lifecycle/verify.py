import json
def items(f,k,prefix=''):
    return [i for i in json.load(open(f+'.json'))['items'] if i['kind']==k and i['metadata']['name'].startswith(prefix)]
def workload(f,name='jobset-demo-'):
    w,=items(f,'Workload',name)
    return w
def condition(obj,key):
    return next(i for i in obj['status']['conditions'] if i['type']==key)
def uid(o):return o['metadata']['uid']
def running(f):return sum(p['status']['phase']=='Running' for p in items(f,'Pod','demo-'))
def gang(f):
    g,=items(f,'PodGroup','demo-')
    assert g['spec']['schedulingPolicy']['gang']['minCount']==4
    assert len(items(f,'Pod','demo-'))==4
    assert all(p['spec']['schedulingGroup']['podGroupName']==g['metadata']['name'] for p in items(f,'Pod','demo-'))
    return g
for f in ['before','full','high','after','deactivated','scarce','wait','freed','recovered','control']:
    w=workload(f)
    assert [p['count'] for p in w['spec']['podSets']]==[1,3]
    print(f,condition(w,'QuotaReserved')['reason'],'pods',len(items(f,'Pod','demo-')),'running',running(f),'gang',len(items(f,'PodGroup','demo-')))
    if f!='control': assert uid(w)==uid(workload('before'))
    if f in ('before','high','deactivated'):
        assert items(f,'JobSet')[0]['spec']['suspend'] and not items(f,'Pod','demo-') and not items(f,'PodGroup','demo-')
        assert condition(w,'QuotaReserved')['status']=='False'
    else:
        assert condition(w,'Admitted')['status']=='True' and sum(p['count'] for p in w['status']['admission']['podSetAssignments'])==4
        if f!='control':gang(f)
assert condition(workload('high'),'Evicted')['reason']=='Preempted'
assert items('high','Pod','urgent-')[0]['status']['phase']=='Running'
assert uid(gang('after'))!=uid(gang('full'))
assert all(running(f)==4 for f in ['full','after','recovered'])
assert running('scarce')==running('wait')==0
assert 'minCount (4)' in condition(gang('wait'),'PodGroupInitiallyScheduled')['message']
assert condition(workload('wait','job-waiter-'),'QuotaReserved')['reason']=='WaitingForQuota'
assert items('wait','ClusterQueue')[0]['status']['flavorsReservation'][0]['resources'][0]['total']=='400m'
assert set(map(uid,items('wait','Pod')))==set(map(uid,items('recovered','Pod')))
assert running('control')==3 and not items('control','PodGroup')
print('PASS')
