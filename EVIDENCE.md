# Evidence inventory and limits

[Study](README.md) · [Cases](CASES.md) · [Reproduction steps](REPRO.md)

Run `python3 verify_all.py` here with Python 3.11 or later. It reads local snapshots and invokes the six archived offline checkers. It does not need a cluster or network access. Verification checks consistency of saved evidence. It does not rerun the live experiments.

| Archive | Purpose | Inputs and verification |
|---|---|---|
| [racks](evidence/racks/) | Two workers, one per rack, repeated controls and topology group rejection. | [Kind](evidence/racks/kind.yaml) · [Queue](evidence/racks/q.yaml) · [Checks](evidence/racks/checks.txt) |
| [lifecycle](evidence/lifecycle/) | Single-node Kueue admission, suspension, preemption, reduced capacity and recovery. | [Input](evidence/lifecycle/run.yaml) · [Checks](evidence/lifecycle/checks.txt) |
| [resume](evidence/resume/) | Completion before pause, removal of Kueue, explicit intervention and basic scheduling controls. | [Gang](evidence/resume/gang.json) · [Checks](evidence/resume/checks.txt) |
| [matrix](evidence/matrix/) | Two workers. Group validation, priority, resizing, sequential stages, quota reclamation and preemption. | [Queue](evidence/matrix/q.yaml) · [Checks](evidence/matrix/checks.txt) |
| [extended](evidence/extended/) | Four workers, two per rack. 61 result directories including dry runs, controls and observations at different times. | [Kind](evidence/extended/kind.yaml) · [TAS](evidence/extended/tas.yaml) · [Checks](evidence/extended/checks.txt) |
| [final](evidence/final/) | Resize after progress, staggered completion, forced cross-rack placement, ordered Pod deletion, failure policies, recovery deadlines and shallow integration. | [Follow-up](FOLLOWUP.md) · [Config](evidence/final/kueue.actual) · [Checks](evidence/final/checks.txt) |

## Reading a case

The racks archive uses named inputs such as roles.json and numbered trial directories. The matrix and extended archives use results/CASE/input.json, create.txt, snapshots and events. Snapshot times use UTC where provided. Distinguish Kueue's quota Workload from the native scheduling Workload by API group. Use the relevant ClusterQueue rather than summing every queue in a snapshot. A deleting Pod may still report Running. The outage checks account for its deletion timestamp.

For the two topology reproductions, the public pause image is sufficient. Other archives include local-only workloads, configuration changes and controlled failures. They serve as evidence, not a ready-to-run cluster installer. [Probe source](evidence/extended/finish.go) shows how an index was asked to finish. No image binaries or cluster access credentials are distributed.

## Configuration differences

- The Job report primarily used Kueue v0.20.1. Its node recovery retest used v0.20.4 and a development build. Preferred topology under deep integration used a patched development build. The JobSet experiments used v0.21.2 throughout. Cross-report differences cannot isolate controller effects.
- For the deep trials, [Kueue configuration](evidence/extended/effective-full.txt) follows the [release's e2e feature gates](https://github.com/kubernetes-sigs/kueue/blob/v0.21.2/test/e2e/config/tasapi/deepintegration/controller_manager_config.yaml). The ClusterQueue selected KubeSchedulerDeepIntegration through kueue.x-k8s.io/scheduling-assignment-planner. Verify it on the swap queue in each deep snapshot. Native controls have no such annotation. The [cluster gate comparison](evidence/extended/offflags.txt) concerns Kubernetes API server flags and is separate from the planner configuration.
- In [the timeout run](evidence/extended/timeout.config), readiness and recovery timeouts were 14 seconds with a 5-second requeue backoff. That setup demonstrates repeated admission. The timing does not estimate production latency.
- The scheduler-preemption probes used higher-priority Pods outside the queue. The two-node comparison used two Pods per worker. The repeated-preemption test used a single worker and four 500m Pods. These differ from the Job report's node layout.
- The device test mapped a synthetic DeviceClass to quota and compared Pod references to generated ResourceClaims. It did not establish actual GPU sharing, allocation or application success.
- Five preliminary planner configurations lacked the required simulator gate setup. One submission hit a webhook connection timeout. They were excluded from the 61 result directories. Earlier setup failures in other archives are excluded too. The directory count is not a number of independent failures.
