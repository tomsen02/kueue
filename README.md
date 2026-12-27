# JobSet scheduling with Kueue and Kubernetes

**Compatibility study · December 24–25 and 27, 2026**  
Kubernetes v1.37.0 · JobSet v0.13.1 · Kueue v0.21.2 · local kind clusters

[Two topology reproductions](REPRO.md) · [Comparison with all 27 Job cases](CASES.md) · [Follow-up experiments](FOLLOWUP.md) · [Evidence and verification](EVIDENCE.md)

## What fails

A JobSet can reserve all 5.6 CPU in a queue while none of its four Pods can start. In one run, deleting the JobSet let the **same waiting 100m Job** run. The constraint was present on the native PodGroup. Kueue had already assigned two Pods to each of two racks.

There are two distinct ways to reach that result.

1. **One role, two replicas.** JobSet requires all four Pods on one rack. Kueue does not derive that requirement from the native scheduling field. Adding a matching Kueue annotation on the template prevented the reservation in three of three runs. [Failure](evidence/racks/results/whole-1/check.json) · [Waiter after deletion](evidence/racks/results/whole-1/release.json) · [Control](evidence/racks/results/aligned-1/check.json)
2. **Two roles, two Pods each.** Giving both roles the same required rack annotation still allows a different rack per role. The tested shared PodSet group annotation was rejected for this 2+2 shape. [Input](evidence/racks/roles.json) · [Placement](evidence/racks/results/roles-1/check.json) · [Rejection](evidence/racks/log-grouped-1)

Kueue's [JobSet adapter](https://github.com/kubernetes-sigs/kueue/blob/v0.21.2/pkg/controller/jobs/jobset/jobset_controller.go#L115-L135) builds one PodSet per ReplicatedJob and reads the template metadata for topology. JobSet can create one native scheduling group spanning those roles. Checking the topology key alone misses the scope of the group.

## Scope and decision guide

This follows [the JobSet request on #17290](https://github.com/kubernetes-sigs/kueue/issues/17290#issuecomment-8028457608) and [the controller integration tracker #13707](https://github.com/kubernetes-sigs/kueue/issues/13707). The six investigation areas below follow #17290. The ten numbered observations in [the comparison](CASES.md) preserve a separate discussion index. Several observations describe the same causal chain.

**Supported** means a tested scenario ran as requested. **Conditional** means the result depended on a stated condition. **Incompatible** means a particular combination failed to meet its constraints or make progress. **Unverified** means a required path was unavailable or the evidence cannot decide the question. These labels describe the sampled versions and inputs.

| Area | Assessment | Evidence and limits |
|---|---|---|
| Topology | Supported for a matching single-role request with room. Incompatible for the two cases above. | [Small request](evidence/racks/results/small-1/check.json) ran on one host. [Four larger Pods](evidence/extended/results/6b/check.json) ran on two hosts in one rack. With different keys, [a feasible rack can be missed](evidence/extended/results/6c-2/late.json). |
| TAS node replacement | Conditional | [Before completion](evidence/extended/results/3-stop/downlater.json), two replacements ran while a worker was unreachable. [After one index completed](evidence/extended/results/3-after-stop/downlater.json), one replacement also ran. Direct [Pod deletion](evidence/extended/results/3-wait-one/final.json) left a replacement pending at the last sample. |
| Partial admission | Unverified past the admission boundary | The ordinary Job minimum annotation did not reduce the JobSet request. [200m](evidence/extended/results/1a/half.json) could not admit two of three Pods. [300m](evidence/extended/results/1a/full.json) admitted all three. No partial run took place. |
| Elastic resizing | Conditional for native resizing. Job slice path unavailable. | Kueue [rejected the elastic Job annotation](evidence/extended/results/2/create.txt). Native resizing with Kueue replaced the Pods, including when [expansion exceeded quota](evidence/matrix/results/over/after.json). |
| Preemption | Conditional on initiator and retry budget | Kueue evicted the entire JobSet and [readmitted it](evidence/extended/results/7a-all/resumed.json). Scheduler preemption of four Pods twice exhausted a child Job's retry budget of six. [Second interruption](evidence/extended/results/7b-twice/final.json) |
| Eviction and readmission | Supported before completion in the control. Incompatible in the tested fixed-minimum recovery case. | [Untouched group](evidence/resume/results/untouched-1/resumed.json) resumed. With one of four child Jobs complete, three remained pending against a minimum of four in 3/3 preemption runs. The [unmanaged pause control](evidence/resume/results/plain-1/resumed.json) reproduced this without Kueue. |

## What the controls establish

**Placement.** If no rack can fit the gang, delaying reservation can protect other queued work. If a feasible rack exists, an admission check alone may still pick the wrong one. With the [deep planner](evidence/extended/effective-full.txt), one layout passed twice. Reversing the node labels led to [four pending Pods and 6 CPU reserved](evidence/extended/results/9b-reverse/late.json). Restricting that same layout to the feasible rack [ran all four](evidence/extended/results/9b-reverse-pin/check.json). This extends case 9b to JobSet. The equivalent ordinary Job experiment remains open.

**Recovery.** The child Job's completion unit matters. In the [timeout trial](evidence/extended/results/timed/), each of four child Jobs had one Pod. After one finished, Kueue admitted three Pods and the group required four. Two timeout cycles released quota, letting a smaller Job run, but each new PodGroup again required four. Lowering an inferred minimum during a separate diagnostic run allowed the waiting Pods to run. Changing an explicit user minimum would change the requested semantics.

**Visibility.** The [missing external group](evidence/extended/results/8a/late.json) and [resumed gang](evidence/extended/results/timed/waiting.json) had pending Pods without a PodScheduled condition at sampling. The [infeasible placement](evidence/extended/results/9b-reverse/events.json) surfaced FailedScheduling. [Preferred topology under deep planning](evidence/extended/results/9a/events.json) produced a Workload warning before any Pods existed. Looking at Pod events alone misses important failures.

**Resize after progress.** With one index already complete, raising a two-index JobSet to four left three unfinished indexes against a native minimum of four. In three managed trials all three were pending. In three trials outside Kueue the original worker stayed up and the two new workers waited. [Paired results and controls](FOLLOWUP.md)

## Recommended first contribution

1. Add paired e2e coverage for the single-role and 2+2 inputs. Assert the PodGroup constraint, per-role host assignments, quota and waiting Job state. Retain positive controls for valid placement. Agree on the expected queue behavior before asserting the fix.
2. Document the supported single-role case and the limit of per-role annotations. Include how to distinguish a missing native topology gate from incompatible placements.
3. Ask the working group whether to derive the native constraint, report unsupported combinations early, or extend placement across PodSets. Keep a working same-key configuration valid. Treat [native API support #13150](https://github.com/kubernetes-sigs/kueue/issues/13150) as related work.

The ordinary Job partial-admission guard has no demonstrated trigger on this JobSet path. The experiments used explicit policies and do not establish a safe webhook default. Retry handling, device accounting and priority validation need separate ownership decisions.

This study used AI assistance to prepare experiments, check recorded objects and draft the analysis. No production frequency, GPU throughput or application-level recovery is inferred.
