"""Check the local snapshots. No cluster or external libraries required."""
from pathlib import Path
import json
from collections import Counter

def records(path,kind,prefix=''):
    return [x for x in json.loads(Path(path).read_text())['items'] if x['kind']==kind and x['metadata']['name'].startswith(prefix)]
def wl(path,prefix):
    w,=[w for w in records(path,'Workload',prefix) if w['apiVersion'].startswith('kueue.')]
    return w
def status(w,t):
    return next((c['status'], c['reason']) for c in w['status']['conditions'] if c['type']==t)
def check(trial):
    case=trial.split('-')[0]
    if case=='grouped':
        assert 'at least one pod set has only 1 replica' in Path('log-grouped-1').read_text()
        print(trial,'OK: admission webhook rejected 2+2 PodSet grouping')
        return
    path=f'results/{trial}/check.json'
    w=wl(path,'jobset-')
    js,=records(path,'JobSet')
    pods=records(path,'Pod',case+'-')
    groups=records(path,'PodGroup',case+'-')
    key='topology.kubernetes.io/rack'
    expected_wait=case=='aligned'
    assert sum(ps['count'] for ps in w['spec']['podSets'])==4
    assert js['spec']['suspend']==expected_wait
    assert (status(w,'Admitted')[0]=='True')!=expected_wait
    assert records(path,'ClusterQueue')[0]['status']['flavorsUsage'][0]['resources'][0]['total']==('100m' if expected_wait else ('2600m' if case=='small' else '5600m'))
    if case in ('whole','aligned','roles','grouped'):
        waiter=wl(path,'job-waiter-')
        assert status(waiter,'QuotaReserved')==(('True','QuotaReserved') if expected_wait else ('False','WaitingForQuota'))
        assert [p['status']['phase'] for p in records(path,'Pod','waiter-')]==(['Running'] if expected_wait else [])
    if expected_wait:
        assert status(w,'QuotaReserved')==('False','TopologyPlacementFailed') and not groups and not pods
        assert all(x['topologyRequest']['required']==key for x in w['spec']['podSets'])
        print(trial, 'OK: no reservation, waiter running')
        return
    assert len(pods)==4
    assert sorted(x['spec']['schedulingPolicy']['gang']['minCount'] for x in groups)==([2,2] if case.startswith('split') else [4])
    for pg in groups:
        linked=[p for p in pods if p['spec']['schedulingGroup']['podGroupName']==pg['metadata']['name']]
        assert len(linked)==pg['spec']['schedulingPolicy']['gang']['minCount']
        if case!='relaxed':
            assert pg['spec']['schedulingConstraints']['topology']==[{'key':key}]
        if case in ('split','splitann','small'):
            assert len({p['spec']['nodeName'] for p in linked})==1
    if case in ('whole','roles'):
        assert all(x['status']['phase']=='Pending' and not x['spec'].get('schedulingGates') for x in pods)
        assert sorted(Counter(x['spec']['nodeSelector']['kubernetes.io/hostname'] for x in pods).values())==[2,2]
        assert any('minCount (4)' in c.get('message','') for p in pods for c in p['status'].get('conditions',[]))
        print(trial,'OK: admitted, 2+2 assigned, four pending, waiter blocked')
    else:
        assert all(x['status']['phase']=='Running' for x in pods)
        print(trial,'OK: four running')
if __name__=='__main__':
    for trial in ['whole-1','aligned-1','split-1','splitann-1','relaxed-1','roles-1','grouped-1','small-1','whole-2','aligned-2','whole-3','aligned-3']:
        check(trial)
    a,b=['results/whole-1/'+s+'.json' for s in ('check','release')]
    assert wl(a,'job-waiter-')['metadata']['uid']==wl(b,'job-waiter-')['metadata']['uid']
    assert records(b,'Pod','waiter-')[0]['status']['phase']=='Running'
    print('whole-1: same waiting Workload admitted after JobSet removal')
