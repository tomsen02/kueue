# JobSet compared with the ordinary Job investigation

[Study](README.md) · [Peter Chang's original report, November 4 revision](https://docs.google.com/document/d/1XqzVXqy6jViBhOJKVmoVF2KfQs0pL-wKrSANN-mcsk0/edit?usp=sharing) · [Selected upstream inputs](https://gist.github.com/apullo777/535e8024b2e8e452053de954495e9a1b)

[Follow-up experiments and controls](FOLLOWUP.md) cover the additional JobSet variants from §4.2.

## Ten review topics

Numbers T1–T10 identify discussion topics. The IDs in the next section belong to the original Job experiments.

| Topic | What the JobSet evidence adds | Closest Job case |
|---|---|---|
| T1 · Native topology | A native rack requirement can be missing from the Kueue request. A matching template annotation corrected the single-role case. [Control](evidence/racks/aligned.json) | 6b and 6c-2 concern placement. The adapter input is different. |
| T2 · Cross-role groups | A 2+2 gang may be split across racks even when each PodSet is internally aligned. [Two-role example](evidence/racks/roles.json) | One ordinary Job has no two ReplicatedJobs to group. |
| T3 · Shared claims | Two Pods referenced [one generated claim](evidence/extended/results/dra-two/claims.json), yet the admission requested two device units. [One unit](evidence/extended/results/dra-one/late.json) blocked admission. [Two independent claims](evidence/extended/results/dra-control/claims.json) also cost two units. | Resource claims were excluded. See [#14235](https://github.com/kubernetes-sigs/kueue/issues/14235). No driver or real GPU was used. |
| T4 · Elastic resizing | Native resizing under Kueue recreated all running Pods. [Without Kueue](evidence/matrix/results/scaleplain/), the two original Pods survived. [Without WAS](evidence/matrix/results/no-was/), managed resizing still replaced them. | 2 used Workload slices. This is a different mechanism. |
| T5 · Sequential execution | [A Complete dependency](evidence/matrix/results/sequence/) reserved 400m while only the first 200m stage ran, then dropped to 200m. The [second snapshot](evidence/matrix/results/sequence/stage2.json) still shows the original 400m assignment, two reclaimable Pods and 200m of actual queue usage. Up-front reservation may be deliberate. | Cross-role dependencies have no direct equivalent. |
| T6 · Reclaiming quota | Four one-Pod child Jobs dropped to [300m](evidence/matrix/results/role/) after one completed. One four-index child Job retained [400m](evidence/matrix/results/indexed/) after one index completed. | §5.3 raised this question. Admission count and group minimum can diverge. |
| T7 · Priority validation | Separate role groups with different priorities passed JobSet creation. Kubernetes rejected the native scheduling Workload. [Without Kueue](evidence/matrix/results/prio-plain/check.json) the failure persisted. [Equal priorities](evidence/matrix/results/prio-same/check.json) worked. | The Job matrix did not cover cross-role priorities. |
| T8 · Recovery | JobSet recreated the PodGroup on resume. With one finished child, three remaining Pods could not meet four. [Evidence](evidence/resume/results/gang-1/) | 5 saw a similar stall while retaining the Job PodGroup. |
| T9 · Topology gate | The JobSet kept the field, but the native PodGroup lost it. [Gate off](evidence/extended/results/6-off/late.json) | Similar to 6-off. This control bypasses Kueue. |
| T10 · Preferred topology | In the deep planner, the Workload existed and showed [AssignmentError](evidence/extended/results/9a/events.json). | In 9a the earlier Job build failed during Workload creation. Versions and configurations differ. |

## Appendix A comparison

Counting 6d and 6e separately yields 27 IDs. Seven hit a **boundary** before the Job mechanism could run. The other 20 have JobSet analogues, including the **extension** of 9b, which the original report left open. An analogue addresses the same question using JobSet. It does not establish equal timing, configuration or root cause.

| Job ID | Comparison | JobSet result and evidence |
|---|---|---|
| 1a | Boundary | [Minimum two](evidence/extended/results/1a/) still requested three. The [staggered control](evidence/final/results/stagger/) ran only after full admission. |
| 1a-eqp | Boundary | [Matching completions to parallelism](evidence/extended/results/1a-eqp/) still completed three indexes at full quota. |
| 1a-control | Boundary | [Removing the scheduling policy](evidence/extended/results/1a-control/) did not enable partial admission. |
| 1b | Boundary | [Minimum three](evidence/extended/results/1b/) never received an admission for two. No failed unsuspend under partial admission was demonstrated. |
| 2 | Boundary | [Webhook rejection](evidence/extended/results/2/create.txt) ruled out the Job slice experiment. The [native resize after progress](evidence/final/results/grow-default/) follows a separate path described under T4 and T8. |
| 2-explicit | Boundary | [Explicit minimum](evidence/extended/results/2-explicit/create.txt) also failed validation with the elastic annotation. Separate [native test](evidence/matrix/results/scaleexplicit/) rejected a reduction below the minimum. |
| 3 | Analogue | [Worker outage](evidence/extended/results/3-stop/) recovered. [No alternative rack](evidence/extended/results/3-none/) led to eviction, then recovery when unblocked. |
| 3-after | Analogue | A [worker outage](evidence/extended/results/3-after-stop/) recovered with the old Pod terminating. In an [ordered outage](evidence/final/results/3-after-gap/), the lost Pod disappeared before replacement and the replacement waited. Direct deletion of [one](evidence/extended/results/3-wait-one/) or [both](evidence/extended/results/3-wait-both/) active Pods left replacements pending at last observation. |
| 4 | Analogue | [Before progress](evidence/lifecycle/recovered.json) the group ran after capacity returned. JobSet can recreate its PodGroup. |
| 5 | Analogue | [Two timeout cycles](evidence/extended/results/timed/) repeated the stall. [Minimum three](evidence/extended/results/explicit3/) allowed the remaining three to run, [minimum four](evidence/extended/results/explicit4/) did not. |
| 6-off | Analogue | [Disabled](evidence/extended/results/6-off/) ran across racks. [Enabled](evidence/extended/results/6-on/) held the same four-Pod input pending. |
| 6a | Analogue | [Native rack constraint alone](evidence/extended/results/6a/) ran on one rack. |
| 6b | Analogue | [Same required key](evidence/extended/results/6b/) worked for one role. T2 shows the cross-role limit. |
| 6c | Analogue | [No feasible rack](evidence/extended/results/6c/) with one shared group value. Four pending, 6 CPU admitted. [Native only](evidence/extended/results/6c-control/) ran. |
| 6c-2 | Analogue | [Feasible rack missed](evidence/extended/results/6c-2/). [Pinning](evidence/extended/results/6c-2-pin/) or [reversing labels](evidence/extended/results/6c-2-reverse/) ran all four. |
| 6d | Analogue | [Required block](evidence/extended/results/6d/) and required native rack fit one rack. With [a forced split](evidence/final/results/6d-split/), all four waited while holding 6 CPU. |
| 6e | Analogue | [Preferred rack](evidence/extended/results/6e/) worked with available capacity. |
| 6f | Analogue | [Preferred block](evidence/extended/results/6f/) worked in one rack. A [forced split](evidence/final/results/6f-split/) left all four pending with 6 CPU held. |
| 7a | Analogue | Kueue preemption followed by recovery worked for [all](evidence/extended/results/7a-all/) and [single](evidence/extended/results/7a-single/). |
| 7b-single | Analogue | [Scheduler preemption](evidence/extended/results/7b-spread-single/) displaced one Pod and retained quota during recovery. |
| 7b-all | Analogue | [One round](evidence/extended/results/7b-spread-all/) recovered. [Two rounds](evidence/extended/results/7b-twice/) produced eight failures against a limit of six. This is context for T8, not a separate adapter defect. |
| 8a | Analogue | [Missing external group](evidence/extended/results/8a/) left three Pods pending with 300m reserved. |
| 8b | Analogue | [Pre-created group](evidence/extended/results/8b/) ran all three at full quota. External groups remain outside the original support scope. |
| 8c | Boundary | [External group](evidence/extended/results/8c/) received no two-Pod admission. At full quota all three ran. |
| 8d | Analogue | [Child Job policy plus a missing template group](evidence/extended/results/8d/) stalled without top-level JobSet scheduling. With top-level scheduling, [template group](evidence/matrix/results/reject-pod/) and [child policy](evidence/matrix/results/reject-job/) were rejected individually. |
| 9a | Analogue | [Preferred](evidence/extended/results/9a/) failed in deep planning. [Required](evidence/extended/results/9-same/) and [native planner preferred](evidence/extended/results/native-9a/) ran. |
| 9b | Extension | [Initial layout](evidence/extended/results/9b/) worked twice including [repeat](evidence/extended/results/9b-repeat/). [Reversed labels](evidence/extended/results/9b-reverse/) stalled despite a [working pinned rack](evidence/extended/results/9b-reverse-pin/). |

## What remains open

- **Admission and defaulting.** Staggered progress at full quota leaves ordinary Job partial admission, the tail after partial admission, injected gang defaults and slice accounting unresolved.
- **Scheduling.** The [additional placements](FOLLOWUP.md) cover forced splits and an isolated shallow configuration. The tests do not exhaust all scheduler flags or cross-role placements.
- **Recovery.** The ordered outage changes several timing and deletion conditions together. The policy and deadline experiments cover a single pressure episode per configuration. Neither long-term reliability nor a general recovery guarantee follows.
- **Scope.** No conclusions about other frameworks, MultiKueue, ProvisioningRequest, physical failure, real devices or ordinary Job behavior on the same new release. Most configurations have a single sample.
