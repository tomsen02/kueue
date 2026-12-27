# Two topology reproductions for JobSet

[Study](README.md) · [Recorded versions](evidence/racks/versions.txt) · [Images](evidence/racks/images.txt) · [Capacity](evidence/racks/capacity.txt) · [Offline results](evidence/racks/checks.txt)

## Common setup

Use an isolated kind cluster with Kubernetes v1.37.0, Kueue v0.21.2 and JobSet v0.13.1. The [kind configuration](evidence/racks/kind.yaml) enables GenericWorkload, WorkloadWithJob, TopologyAwareWorkloadScheduling and the scheduling.k8s.io/v1beta1 API. Enable JobSetWorkloadAwareSchedulingAPI on JobSet. Enable the JobSet and batch Job integrations and topology-aware scheduling in Kueue. Leave waitForPodsReady timeout recovery off for these two reproductions.

From the report directory, the commands below assume a fresh cluster named jsracks-1224 with the two controllers installed and ready. Use its dedicated kubeconfig. The archived manifests use the default namespace. The files are JSON or YAML Kubernetes manifests.

~~~sh
cd evidence/racks
test "$(kubectl config current-context)" = kind-jsracks-1224 || exit 1
kubectl label node jsracks-1224-worker demo.example.com/pool=training topology.kubernetes.io/rack=a
kubectl label node jsracks-1224-worker2 demo.example.com/pool=training topology.kubernetes.io/rack=b
kubectl apply -f q.yaml
kubectl wait --for=condition=Active clusterqueue/training --timeout=60s
~~~

Each worker in the experiment had 4 CPU and 600m requested by other Pods. Each rack could fit two 1400m Pods and had at least 100m left. Confirm the free capacity on both workers before submitting. Keep the control plane outside the training flavor. The queue has 5600m and BestEffortFIFO. The test Pods use the public pause image.

## 1 · One role with two replicas

[whole.json](evidence/racks/whole.json) creates two child Jobs, each with two Pods. JobSet requests a single gang with a native rack constraint. Wait for Kueue admission and Pod creation before submitting the small Job.

~~~sh
kubectl -n default create -f whole.json
kubectl -n default get workloads.kueue.x-k8s.io,podgroups.scheduling.k8s.io,pods -o yaml
kubectl -n default create -f waiter.yaml
kubectl -n default get workloads.kueue.x-k8s.io,podgroups.scheduling.k8s.io,pods -o yaml
kubectl get clusterqueue training -o yaml
~~~

Inspect the Kueue Workload's PodSet topology request and admission, the native PodGroup's topology and minimum, and each Pod's hostname selector and scheduling gates. The controller updates these asynchronously. Take another snapshot after reconciliation.

| Input | Recorded behavior |
|---|---|
| [whole](evidence/racks/results/whole-1/check.json) | All four Pending, no scheduling gates left, selectors split 2+2, one group requiring four on one rack. ClusterQueue usage 5600m. Waiter reports WaitingForQuota. Reproduced in 3/3 trials. |
| [After deletion](evidence/racks/results/whole-1/release.json) | Deleting only the JobSet let the same waiter Workload run. Verified in the first trial. |
| [aligned](evidence/racks/results/aligned-1/check.json) | Adding the same required topology key to the single role's Kueue annotation resulted in TopologyPlacementFailed for the JobSet. The waiter ran. Reproduced in 3/3 trials. |

Use the following cleanup only for objects created by this example. Record the waiter state between the two commands.

~~~sh
kubectl -n default delete -f whole.json
kubectl -n default get workloads.kueue.x-k8s.io,pods -o wide
kubectl -n default delete -f waiter.yaml
~~~

Repeat with [aligned.json](evidence/racks/aligned.json) in place of whole.json. For this control, wait for the placement failure before creating the waiter. Clear the trial resources and wait for the queue to return to zero usage before each new trial.

## 2 · Two roles sharing one group

Repeat the sequence using [roles.json](evidence/racks/roles.json). Each of master and worker has one Job with two Pods. Each role includes the same Kueue required rack key. The native JobSet policy groups all four.

- [Observed](evidence/racks/results/roles-1/check.json) in one trial. Each role got one rack, the two racks differed, all four Pods waited and the small Job lacked quota.
- After cleanup, try `kubectl -n default create -f grouped.json`. [grouped.json](evidence/racks/grouped.json) adds a common podset-group-name. The [webhook response](evidence/racks/log-grouped-1) rejects this 2+2 combination. This finding applies to the tested shape.
- Positive controls use [split.json](evidence/racks/split.json) for independent groups, [relaxed.json](evidence/racks/relaxed.json) to drop only the native rack condition or [small.json](evidence/racks/small.json) to fit all four in one rack. Each ran four Pods. Splitting the group changes the user's requirement.

**Desired outcome for discussion.** When the whole group cannot fit, avoid reserving all queue quota for a placement that cannot run. Preserve feasible placements. The study does not choose between up-front validation, explicit diagnostic feedback and changes to placement.
