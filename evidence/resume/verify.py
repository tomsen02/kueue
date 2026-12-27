from pathlib import Path
import json
from datetime import datetime
def read(name):
    return json.loads((folder/(name+'.json')).read_text())
def pick(s,kind,start=''):
    return [x for x in read(s)['items'] if x['kind']==kind and x['metadata']['name'].startswith(start)]
def one(s,kind,start=''):
    obj,=pick(s,kind,start)
    return obj
def puids(s,phase,what=None):
    return {x['metadata']['uid'] for x in pick(s,'Pod',(what or tag)+'-') if x['status']['phase']==phase}
def pg(s):
    return one(s,'PodGroup',tag+'-')
def minimum(s):
    return pg(s)['spec']['schedulingPolicy'].get('gang',{}).get('minCount')
def held(s):
    return one(s,'ClusterQueue')['status']['flavorsUsage'][0]['resources'][0]['total']
def wl(s):
    return one(s,'Workload','jobset-'+tag+'-')
def condition(obj,t):
    return any(c['type']==t and c['status']=='True' for c in obj['status']['conditions'])
def seconds(start,end):
    return round((datetime.fromisoformat(read(end)['at'])-datetime.fromisoformat(read(start)['at'])).total_seconds(),2)
assert __debug__
for folder in sorted(Path('results').iterdir()):
    if not folder.is_dir():continue
    tag=folder.name.split('-')[0]
    n=4 if tag=='untouched' else 3
    managed=not tag.startswith('plain')
    blocked=tag in ['gang','plain']
    assert len(puids('running','Running'))==4
    successful=puids('pre','Succeeded')
    assert len(successful)==4-n and len(puids('pre','Running'))==n
    assert one('stopped','JobSet')['spec']['suspend'] and not one('resumed','JobSet')['spec']['suspend']
    assert not pick('stopped','PodGroup',tag+'-')
    assert pg('pre')['metadata']['uid']!=pg('resumed')['metadata']['uid']
    assert puids('resumed','Succeeded')==successful
    if managed:
        assert condition(wl('stopped'),'Preempted') and len(puids('stopped','Running','urgent'))==1
        assert condition(wl('resumed'),'Admitted')
        assignment,=wl('resumed')['status']['admission']['podSetAssignments']
        assert assignment['count']==n and assignment['resourceUsage']['cpu']==str(n*100)+'m'
        if n==3:
            assert wl('pre')['status']['reclaimablePods']==[{'count':1,'name':'worker'}]
            assert len(puids('check','Running','waiter'))==1
    else:
        for s in ('running','pre','stopped','resumed','late'):
            assert not any(x['apiVersion'].startswith('kueue.') for x in pick(s,'Workload'))
            assert held(s)=='0'
    assert minimum('resumed')==(None if tag=='basic' else 4)
    if blocked:
        end='beforePatch' if folder.name=='gang-1' else 'late'
        ids=puids('resumed','Pending')
        assert len(ids)==3 and ids==puids(end,'Pending') and minimum(end)==4
        if managed:
            assert condition(wl(end),'Admitted') and wl(end)['status']['admission']['podSetAssignments']==[assignment]
            assert held(end)=='400m' and len(puids(end,'Running','waiter'))==1
        print(folder.name,'pending 3, minCount 4, observed', seconds('resumed',end),'s, queue usage at resumed',held('resumed'))
        if end=='beforePatch':
            assert minimum('afterPatch')==3 and pg(end)['metadata']['uid']==pg('afterPatch')['metadata']['uid']
            assert ids==puids('afterPatch','Running') and held('afterPatch')==held(end)
            assert wl('afterPatch')['status']['admission']==wl(end)['status']['admission']
            print('same PodGroup and Pod UIDs, 3 running after 4 -> 3, snapshot interval',seconds(end,'afterPatch'),'s')
        else:continue
    else:
        assert len(puids('check','Running'))==n
    assert condition(one('finished','JobSet'),'Completed') and len(puids('finished','Succeeded'))==4
    print(folder.name,'completed')
