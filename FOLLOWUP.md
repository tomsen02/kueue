# JobSet follow-up experiments

[Overview](README.md) · [Cases and IDs](CASES.md) · [Snapshots and checks](evidence/final/) · [Offline assertions](evidence/final/verify.py)

These probes address the JobSet variants of §4.2 of [the Job study](https://docs.google.com/document/d/1XqzVXqy6jViBhOJKVmoVF2KfQs0pL-wKrSANN-mcsk0/edit?usp=sharing). They extend the original ten topics. The test cluster ran Kubernetes v1.37.0, JobSet v0.13.1 and Kueue v0.21.2. Unless a repeat is specified, each configuration was sampled once. Pending describes the observation window.

## Growing from two to four after index 0 completed · T4 and T8

An Indexed child Job started two Pods. After index 0 completed, a single [patch](evidence/final/results/grow-default/patch.json) raised both parallelism and completions to four. The child Job UID and the completion of index 0 survived. Only three indexes still needed work.

| Group configuration | What survived the resize | Last sample |
|---|---|---|
| Kueue, default whole-JobSet gang | The original running Pod disappeared. A new quota Workload and a new PodGroup with minimum four replaced the old ones. | Three pending and 400m held in [trial 1](evidence/final/results/grow-default/), [trial 2](evidence/final/results/grow-default2/) and [trial 3](evidence/final/results/grow-default3/). |
| No queue label, same gang | The original running Pod and PodGroup survived. The minimum rose to four. | One running and two new Pods pending in [trial 1](evidence/final/results/grow-unmanaged/), [trial 2](evidence/final/results/grow-unmanaged2/) and [trial 3](evidence/final/results/grow-unmanaged3/). |
| Kueue, [no native gang](evidence/final/results/grow-plain/) | The running Pod was replaced. | All three remaining indexes ran. |
| Kueue, [per-Job minimum two](evidence/final/results/grow-low/) | The running Pod was replaced. | All three remaining indexes ran. The scope and minimum both differ from the whole-JobSet gang. |

The first pair used unpinned 100m Pods. The two repeat pairs pinned the same small requests to one worker with room for all of them. Compare the Pod and PodGroup UIDs in each pair of **done** and **later** snapshots. The stall also occurred without Kueue. The managed resize additionally interrupted the surviving worker. This extends T4 and T8 to a resize after progress. It does not establish that Kueue alone caused the stall or that an explicit user minimum should be reduced.

## Forced cross-rack placement · T1, cases 6d and 6f

Each rack had one eligible worker. Each worker could take two of four 1500m Pods. Both workers shared a block. JobSet required one rack for the group.

| Kueue topology request | Result |
|---|---|
| [Required block](evidence/final/results/6d-split/) | 6 CPU reserved. Two Pods selected per rack. All four pending. |
| [Preferred block](evidence/final/results/6f-split/) | Same split, quota and pending count. |
| [Required block, native rack constraint removed](evidence/final/results/split-no-was/) | All four ran across the two racks. The gang remained enabled. |
| [Required rack on both sides](evidence/final/results/split-rack/) | Kueue reported TopologyPlacementFailed before reserving quota. No Pods were created. |

The block request is satisfiable across the two racks. The native rack requirement makes the combination infeasible. The expected result in this layout is waiting without reserving the six CPUs. The older 6d and 6f controls with room in one rack still stand.

## Staggered completion · T6, case 1a boundary

With [three indexes and a minimum annotation of two](evidence/final/results/stagger/), Kueue created no Pods at 200m. At 300m all three ran. Completing indexes one at a time left the queue using 300m after each of the first two completions and zero after the third. This exercises staggered progress at full admission only. Ordinary Job tail behavior after partial admission remains untested for JobSet.

## Removing a lost Pod before its replacement · T8, case 3-after

Three indexes ran across two workers. Index 0 finished. Its worker also hosted index 1. We stopped that kind worker, waited for the unreachable taint, and force-deleted the lost index 1 Pod only after the worker was stopped. A temporary namespace [Pod count limit](evidence/final/results/3-after-gap/barrier.json) prevented early replacement. It was removed after [the gap](evidence/final/results/3-after-gap/gap.json). The Pod watch replayed from the old Pod's resource version in [the outage snapshot](evidence/final/results/3-after-gap/down.json) shows [deletion at 3240 before creation at 3269](evidence/final/results/3-after-gap/index1-watch.json).

The [replacement](evidence/final/results/3-after-gap/late.json) was pending even though its host selector had moved to a healthy worker. At the [post-recovery sample](evidence/final/results/3-after-gap/back.json) index 2 was running, index 1 was pending, and 4500m remained reserved. The PodScheduled condition still reported SchedulingGated even though the Pod spec had no remaining gate. This alone cannot identify the scheduler's reason for waiting.

The [earlier outage](evidence/extended/results/3-after-stop/downlater.json) recovered while the old Pod was terminating. Toleration duration, the use of force deletion and the temporary creation barrier also differ. This comparison establishes the order and outcome in one controlled outage. It does not isolate the cause or prove a permanent stall.

## Scheduler preemption · T8, cases 7b-single and 7b-all

The child Job had four 1500m Pods on two workers and a retry limit of six. A higher-priority 1500m Pod outside the queue requested a slot on one worker. We separately tested single-Pod disruption and group disruption in isolated queues on different racks. In each mode the comparison kept placement and priority unchanged. We took the pressure sample while the intruder was running and then removed it. The timeout trials below held pressure longer.

| Disruption mode | Default Job failure count | With an Ignore rule for DisruptionTarget=True |
|---|---|---|
| One Pod | [1](evidence/final/results/7b-control-single/) | [0](evidence/final/results/7b-policy-single/) |
| Entire gang | [4](evidence/final/results/7b-control-all/) | [0](evidence/final/results/7b-policy-all/) |

The event UIDs identify the original Pods that were displaced. In each pressure sample the ClusterQueue still held 6 CPU. The failure policy changed the retry count but did not prevent preemption. The rule covers disruptions other than preemption as well. This test does not justify applying it to every JobSet by default.

All four trials returned to four running Pods. Using Pod creation times, the gaps from intruder creation to the last replacement's creation were 10 seconds in both single-Pod trials, 80 seconds for the default group and 81 seconds for the group with the Ignore rule. These are individual observations, not a performance comparison.

## Expiry while recovering from preemption · T8, cases 7b-single and 7b-all

[Recovery timeout](evidence/final/timeout.actual) was 14 seconds, startup timeout 45 seconds and requeue backoff five seconds. We restored default failure counting and kept the higher-priority Pod running until eviction. Both [single](evidence/final/results/7b-timeout-single/transitions.json) and [group](evidence/final/results/7b-timeout-all/transitions.json) transitioned from WaitForRecovery to PodsReadyTimeout in 14 seconds. Both JobSets were suspended. We then removed the intruder. [Single](evidence/final/results/7b-timeout-single/released.json) and [group](evidence/final/results/7b-timeout-all/released.json) ClusterQueue usage and reservation both reached zero. The group queue counters lagged behind the original Workload eviction snapshot.

Both recovered with the same Kueue Workload UID. In [single mode](evidence/final/results/7b-timeout-single/end.json) four Pods ran after readmission. In group mode [the first readmission](evidence/final/results/7b-timeout-all/obs-1.json) held quota with no replacement Pods yet. A [second eviction](evidence/final/results/7b-timeout-all/obs-7.json) followed 45 seconds after readmission, matching the startup timeout. The [next admission](evidence/final/results/7b-timeout-all/end.json) returned to four running Pods. These timeouts were deliberately short. The group control also took about 80 seconds to recreate Pods without timeout recovery.

## Shallow scheduler integration · T1 and T10, cases 6b, 9a and 9b

The [controller log](evidence/final/shallow.gates.json) confirms SchedulerLibraryIntegration enabled and SchedulerLibraryDeepIntegration disabled. The [queue](evidence/final/shallow.queue.json) had no custom assignment planner. The [preferred rack](evidence/final/results/shallow-9a/) and [required rack](evidence/final/results/shallow-6b/) cases each ran four Pods on one rack.

The mixed-key case required one rack in Kueue and one x-group value in the native PodGroup. Both workers on the selected rack were needed. Each letter below represents a worker's x-group value. Only two equal letters make a rack feasible.

| Rack 1 | Rack 2 | Unpinned | Pinned to the feasible rack |
|---|---|---|---|
| AB | AA | [Rack 1 selected](evidence/final/results/shallow-initial/), four pending with 6 CPU reserved | [Rack 2](evidence/final/results/shallow-initial-pin/), four running |
| AA | AB | [Rack 1 selected](evidence/final/results/shallow-9b/), four running | [Rack 1](evidence/final/results/shallow-pin/), four running |

The preferred-topology error from the deep trial did not reproduce under this configuration. The mixed-key placement problem did. The [earlier deep run](evidence/extended/results/9b-reverse/) missed the feasible rack on the opposite layout. Other gate settings differ between the two experiments, and neither identifies a deterministic rack selection rule.

## How the samples were collected

The [five-node cluster](evidence/final/kind.yaml) used [JobSet scheduling and native resizing](evidence/final/jobset.actual) and the [base Kueue configuration](evidence/final/kueue.actual). Both controllers ran on the control-plane node. The [worker layout](evidence/final/nodes.txt), [base queue](evidence/final/q.yaml), [topology queue](evidence/final/tas.yaml), [priorities](evidence/final/priority.yaml) and [probe source](evidence/final/finish.go) are included. The probe waits for an explicit finish request. To complete one index we invoked `/task finish` inside its container. The local probe image tag in each input is not a public image.

Read each result directory in timestamp order using the UTC `at` field. The quota Workload belongs to the Kueue API. Kubernetes can also create a scheduling Workload with the same kind. The directory's input and snapshots, including Pod UIDs and selected node labels, are authoritative for that trial. Each growth or preemption trial had its own namespace and queue. For those trials match the ClusterQueue name to the namespace, since snapshots also contain unrelated queues. Forced placement, node loss and shallow integration used the swap queue. The extra node selector in the forced split excluded the worker used by the small repeat growth tests.

[Offline verification](evidence/final/checks.txt) checks the captured objects. To run the checks from this directory, use `python3 -I verify_all.py`. No live cluster or credentials are required.

The [client and server versions](evidence/final/versions.json) were outside kubectl's supported minor version skew. The client warned about that mismatch. We used the recorded API objects and events for assertions. An initial queue setup attempt reached the webhook before it was listening. Queue creation was retried and both queues became active before any trial.
