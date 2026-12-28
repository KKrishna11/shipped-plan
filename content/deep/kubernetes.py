# -*- coding: utf-8 -*-
"""Deep page: Kubernetes."""

from diagrams import chain, steps

PAGE = {
 "title": "Kubernetes",
 "standfirst": "Kubernetes is a database of what you want, plus a set of loops that keep making the world match it. Every command you type writes to that database and then waits. Everything that surprises you in production is a loop doing exactly what you asked, or a number you never set. This page is about the numbers and the loops.",
 "what": {
  "plain": "A cluster is a control plane and some worker nodes. The control plane stores desired state in etcd, exposes it through an API server, and runs controllers that compare that state to reality and act on the difference. A node runs a kubelet that starts containers and reports back. You describe what you want as YAML: a Deployment saying three replicas of this image, a Service saying send traffic for this name to those pods. Kubernetes does not run your application; it runs loops that keep your application running, and every behaviour you can observe comes from one of those loops.",
  "picture": "A team deploys a new version on a Friday. The readiness probe points at a path that returns 200 before the cache has warmed, so pods report ready in two seconds, take traffic, and time out for thirty. The rollout finishes because every pod is technically ready. Two hundred requests fail, the dashboard shows a green deploy, and the only signal is a customer email. Nothing in Kubernetes was broken. The probe was measuring the wrong thing, and the rollout had no reason to wait.",
  "aside": "Kubernetes is not hard because the API is large. It is hard because it is a system of independent loops, and the interesting failures happen in the gaps between them: a scheduler that cannot fit a pod, a controller that keeps recreating a crashing container, an endpoint list that is empty while every pod says Running.",
 },
 "why": {
  "problem": "You have more than a handful of services, more than one machine, and a requirement that a machine dying at 2am does not become a page. Doing that by hand means a load balancer, a health check, a restart policy, a placement decision and a deploy procedure, written once per service by whoever was on call. Kubernetes makes those five things declarative and identical for every service.",
  "before": "Before it, the answer was a fleet of virtual machines with a configuration management tool and a custom deploy script. It worked, and every team's script was different. Borg and then Kubernetes moved the unit of deployment from a machine to a pod, made the scheduler a shared service, and made the deploy a change to a stored object instead of a sequence of commands on a host.",
  "aside": "The trade is that you gain a control loop and lose direct control. You cannot ssh in and fix it by hand for long, because the next reconcile will undo you. That is the point, and it is also why the learning curve is a change in habits rather than a list of commands.",
 },
 "concepts": [
  {"name": "A cluster is a desired state and a loop that chases it",
   "body": "Every object you create is a row in etcd with a spec, which is what you want, and a status, which is what the controllers last observed. kubectl apply sends the object to the API server, which authenticates you, runs admission webhooks that can mutate or reject it, validates it, and writes it to etcd. That write is the end of your involvement. From there the work is done by controllers, each watching for objects it cares about: the Deployment controller notices a new ReplicaSet is needed, the ReplicaSet controller notices it has two pods and wants three, the scheduler notices a pod with no node and picks one, and the kubelet on that node pulls the image and starts the container. Each one is a loop that runs forever and only acts on a difference. This is why a deleted pod comes back, why editing a live pod is pointless, and why kubectl wait is honest while kubectl get right after apply is a lie.",
   "code": r"""kubectl apply -f deploy.yaml
# deployment.apps/api configured

# what the loop actually did, in order
kubectl get deploy api -o wide          # 3/3 ready
kubectl get rs                          # api-7d9f4c8b6   3   3   0   4m
kubectl get pods -o wide                # three pods, on three nodes

# the object has two halves: what you asked, what it sees
kubectl get deploy api -o jsonpath='{.spec.replicas}{" "}{.status.readyReplicas}{"\n"}'
# 3 3

# delete a pod and watch the loop replace it, with a new name
kubectl delete pod api-7d9f4c8b6-2xk9p
kubectl get pods -w
# api-7d9f4c8b6-2xk9p   1/1   Terminating
# api-7d9f4c8b6-h7lqm   0/1   Pending -> ContainerCreating -> Running

# and the API server's own view of the write
kubectl get events --sort-by=.lastTimestamp | tail -5""",
   "lang": "bash"},
  {"name": "Pods, not containers: what actually runs",
   "body": "A pod is one or more containers that share a network namespace, an IP address and a set of volumes, scheduled together on one node. That shared network namespace is the reason a sidecar can talk to the application over localhost, and the reason two containers in one pod cannot both bind port 8080. Init containers run before the app containers, in order, to completion, which is where you put a migration or a wait-for-dependency loop that should not be part of the app image. The pod is also the unit of scheduling and the unit of replacement: it is not restarted in place, it is deleted and a new one is created, with a new IP and a new name. Containers inside a pod restart individually when they crash, which is why you see a restart count of 6 on a pod that has been Running for an hour. Ephemeral containers are the debug escape hatch for an image with no shell: they join a running pod's namespaces without being able to restart it.",
   "code": r"""kubectl get pod api-7d9f4c8b6-h7lqm -o jsonpath='{.status.podIP}{" restarts="}{.status.containerStatuses[0].restartCount}{"\n"}'
# 10.244.2.31 restarts=6

# two containers, one IP: the sidecar reaches the app on localhost
kubectl exec -it api-7d9f4c8b6-h7lqm -c app -- sh -c 'wget -qO- localhost:8080/health'
kubectl exec -it api-7d9f4c8b6-h7lqm -c envoy -- sh -c 'netstat -tlnp | head -3'

# init containers run in order, and a failure blocks the pod
kubectl get pod api-7d9f4c8b6-h7lqm -o jsonpath='{range .status.initContainerStatuses[*]}{.name}={.state.terminated.reason}{"\n"}{end}'
# migrate=Completed

# no shell in the image: join the namespaces instead of rebuilding it
kubectl debug -it api-7d9f4c8b6-h7lqm --image=busybox --target=app -- sh
# / # ls /proc/1/root/app

# and the reason a pod is never edited in place
kubectl get pod api-7d9f4c8b6-h7lqm -o jsonpath='{.spec.containers[0].image}{"\n"}'
# registry.example.com/api:1.4.0
# changing that on a live pod is rejected or ignored: edit the Deployment""",
   "lang": "bash"},
  {"name": "Deployments, ReplicaSets, and a rollout you can roll back",
   "body": "A Deployment does not own pods. It owns ReplicaSets, and a ReplicaSet owns pods, and that extra layer is what makes a rollout reversible: each version of the pod template becomes a ReplicaSet, and a rollout is one ReplicaSet scaling up while the other scales down. The knobs are maxSurge, how many extra pods you allow above the desired count, and maxUnavailable, how many can be missing, both 25 percent by default and both rounded up or down in ways that surprise people at small replica counts. A rollout only progresses when new pods become ready, so a bad readiness probe stalls the rollout with the old pods still serving, which is a good failure. The revision history is limited, revisionHistoryLimit defaults to 10, and kubectl rollout undo goes back one revision or to a named one. Two details matter in practice: a change to an image tag that did not actually change the template produces no rollout at all, and pods are replaced, never updated, so anything the old pod held in memory is gone.",
   "code": r"""kubectl set image deploy/api api=registry.example.com/api:1.5.0
kubectl rollout status deploy/api --timeout=120s
# Waiting for deployment "api" rollout to finish: 1 out of 3 new replicas updated
# deployment "api" successfully rolled out

kubectl get rs
# NAME             DESIRED   CURRENT   READY   AGE
# api-7d9f4c8b6    0         0         0       2d
# api-5c8b9f7d4    3         3         3       41s

kubectl rollout history deploy/api
# REVISION  CHANGE-CAUSE
# 1         kubectl apply --filename=deploy.yaml
# 2         kubectl set image deploy/api api=registry.example.com/api:1.5.0

# the rollback, and what it does to the ReplicaSets
kubectl rollout undo deploy/api
kubectl rollout status deploy/api

# a rollout that stalls instead of failing loudly
kubectl rollout status deploy/api --timeout=60s
# error: timed out waiting for the condition
kubectl get pods -l app=api
# api-5c8b9f7d4-abcde   0/1   Running   0   3m     <- running, never ready

# what the controller decided, and why it stopped
kubectl describe deploy api | grep -A3 Conditions""",
   "lang": "bash"},
  {"name": "Services, Endpoints, and how traffic finds a pod",
   "body": "Pods come and go with new IP addresses, so nothing talks to a pod IP directly. A Service is a stable virtual IP and DNS name with a selector, and the endpoints controller writes the IPs of pods that match the selector and are ready into an Endpoints object. kube-proxy on each node turns those endpoints into iptables or IPVS rules, so a connection to the ClusterIP is rewritten to one of the pod IPs before it leaves the node. That chain explains the two failures people spend the most time on. A Service with no endpoints means the selector matches nothing, or every matching pod is not ready, and the two have different fixes. A connection refused from a pod to a Service usually means the Service's targetPort does not match the port the container actually listens on. ClusterIP is the default and is only reachable inside the cluster; NodePort opens a port on every node; LoadBalancer asks the cloud for one; a headless Service returns pod IPs in DNS instead of a virtual IP, which is what StatefulSets use for stable per-pod names.",
   "code": r"""kubectl get svc api
# NAME  TYPE        CLUSTER-IP     PORT(S)    AGE
# api   ClusterIP   10.96.14.203   80/TCP     6d

kubectl get endpoints api
# NAME  ENDPOINTS                                      AGE
# api   10.244.2.31:8080,10.244.1.17:8080,10.244.3.9:8080   6d

# the empty case, which is a selector or a readiness problem
kubectl get endpoints api
# NAME  ENDPOINTS   AGE
# api   <none>      6d
kubectl get pods -l app=api --show-labels
# api-7d9f4c8b6-h7lqm  1/1  Running  app=api,tier=backend   <- selector says app=api, pod has it
kubectl describe svc api | grep -E "Selector|Endpoints"
# Selector:  app=api-v2
# Endpoints: <none>

# from inside the cluster: the DNS name, then the IP behind it
kubectl run tmp --rm -it --image=busybox --restart=Never -- sh -c \
  'nslookup api.default.svc.cluster.local; wget -qO- http://api/health'
# Name:  api.default.svc.cluster.local
# Address: 10.96.14.203

# a headless service, for stable per-pod DNS
# clusterIP: None  ->  pg-0.pg.default.svc.cluster.local""",
   "lang": "bash"},
  {"name": "Requests and limits: the numbers that decide eviction and OOM",
   "body": "A request is what the scheduler reserves: it will only place a pod on a node with that much unallocated capacity. A limit is what the cgroup enforces at runtime. CPU and memory behave differently under both. Exceeding a CPU limit does not kill anything, the process is throttled and gets slower, which shows up as latency with no error. Exceeding a memory limit is fatal: the kernel out-of-memory killer kills the process, the container exits 137, and Kubernetes restarts it with a growing backoff. Requests also decide the QoS class, which decides who dies first when a node runs out: BestEffort pods with no requests go first, then Burstable, and Guaranteed pods, where requests equal limits for every container, go last. Two numbers on every container is the minimum bar. A container with no memory limit can take a whole node down; a container with a memory limit far below what it needs will be killed in a loop; a container with a CPU limit and no request gets throttled and cannot be scheduled predictably. LimitRange and ResourceQuota are how a cluster owner stops one namespace from being the reason everyone else is evicted.",
   "code": r"""resources:
  requests: {cpu: 250m, memory: 256Mi}
  limits:   {cpu: "1",  memory: 512Mi}

# what the pod is actually allowed to use, from the cgroup
kubectl exec api-7d9f4c8b6-h7lqm -- cat /sys/fs/cgroup/memory.max
# 536870912          <- 512Mi, the limit

kubectl get pod api-7d9f4c8b6-h7lqm -o jsonpath='{.status.qosClass}{"\n"}'
# Burstable

# the two failures, told apart by one field
kubectl describe pod api-7d9f4c8b6-h7lqm | grep -E "Last State|Reason|Exit Code"
# Last State:  Terminated
#   Reason:    OOMKilled
#   Exit Code: 137
kubectl top pod api-7d9f4c8b6-h7lqm
# NAME                   CPU(cores)   MEMORY(bytes)
# api-7d9f4c8b6-h7lqm     12m          508Mi        <- 99% of the limit

# cpu throttling looks like this instead, and kills nothing
kubectl get pod api-7d9f4c8b6-h7lqm -o jsonpath='{.metadata.annotations}'
# container_cpu_cfs_throttled_periods_total climbing in the metrics

# the namespace guard rails
kubectl create quota team-a --hard=requests.cpu=20,requests.memory=40Gi,pods=60 -n team-a""",
   "lang": "bash"},
  {"name": "ConfigMaps, Secrets, and configuration that survives a restart",
   "body": "A ConfigMap is a bag of key and value that a pod can consume as environment variables or as files in a volume. The difference between those two paths is the whole lesson. Environment variables are read once, at container start, and a change to the ConfigMap changes nothing in a running pod, which is why a config change looks like it did not deploy. A mounted volume is updated in place by the kubelet within about a minute, so the file on disk changes under a running process, which is only useful if the process watches the file. subPath mounts never update at all. A Secret is the same mechanism with base64 encoding, which is not encryption: anyone with get on secrets in that namespace can read it, and the value sits in etcd unless encryption at rest is configured. Committing a Secret manifest to git is the common mistake, and the fix is a controller that pulls from a real secret store. The practical pattern is to treat config as immutable per release: put a checksum of the ConfigMap in the pod template annotation, so a config change produces a new ReplicaSet and a real rollout.",
   "code": r"""kubectl create configmap api-config --from-file=config.yaml
kubectl create secret generic api-secrets --from-literal=DB_PASSWORD=dev

# env: read once at start, never updated
kubectl exec deploy/api -- env | grep LOG_LEVEL
# LOG_LEVEL=info
kubectl edit configmap api-config        # change LOG_LEVEL to debug
kubectl exec deploy/api -- env | grep LOG_LEVEL
# LOG_LEVEL=info                         <- still, until the pod is replaced

# volume: updated in place, eventually, unless it is a subPath
kubectl get deploy api -o jsonpath='{.spec.template.spec.volumes[0].configMap.name}{"\n"}'
# api-config
kubectl exec deploy/api -- cat /etc/api/config.yaml | grep level
# level: debug                            <- the file did change

# the pattern that makes a config change a rollout
kubectl patch deploy api --type=merge -p \
  '{"spec":{"template":{"metadata":{"annotations":{"config/checksum":"'"$(kubectl get cm api-config -o jsonpath='{.data}' | sha256sum | cut -c1-12)"'"}}}}}'
kubectl rollout status deploy/api

# and the fact that a secret is only encoded
kubectl get secret api-secrets -o jsonpath='{.data.DB_PASSWORD}' | base64 -d; echo
# dev
kubectl auth can-i get secrets -n default --as system:serviceaccount:default:api""",
   "lang": "bash"},
  {"name": "Probes: readiness, liveness, and the restart loops they cause",
   "body": "Three probes, three different questions, three different consequences. Readiness asks whether this pod should receive traffic now; a failure removes it from the Service's endpoints and nothing is restarted. Liveness asks whether this container should be killed and restarted; a failure restarts it, with backoff, and a wrong liveness probe turns a slow dependency into a cluster-wide restart storm. A startup probe asks whether the process has finished starting, and while it runs, liveness is disabled, which is the correct way to handle an application that takes two minutes to warm up. The parameters that matter are periodSeconds, timeoutSeconds, failureThreshold and initialDelaySeconds, because a liveness probe with a 1 second timeout and a threshold of 3 will kill a Java service during a GC pause. The rule that keeps you out of trouble: liveness checks only the process itself, readiness checks whether it can serve right now, and neither of them should check a dependency the whole cluster shares, because then a database blip becomes a mass restart.",
   "code": r"""readinessProbe:
  httpGet: {path: /readyz, port: 8080}
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
livenessProbe:
  httpGet: {path: /healthz, port: 8080}    # process only, no database call
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 6
startupProbe:
  httpGet: {path: /healthz, port: 8080}
  failureThreshold: 30                     # up to 150s to start
  periodSeconds: 5

# a failing readiness probe: no traffic, no restart
kubectl get endpoints api
# NAME  ENDPOINTS   AGE
# api   <none>      4m
kubectl describe pod api-5c8b9f7d4-abcde | grep -i readiness
# Warning  Unhealthy  Readiness probe failed: HTTP probe failed with statuscode: 503

# a failing liveness probe: restarts, and a backoff that grows to 5 minutes
kubectl get pod api-5c8b9f7d4-abcde
# NAME                     READY   STATUS    RESTARTS   AGE
# api-5c8b9f7d4-abcde      0/1     Running   7          6m
kubectl describe pod api-5c8b9f7d4-abcde | grep -A2 "Last State"
# Last State:  Terminated
#   Reason:    Error
#   Exit Code: 143                        <- SIGTERM from the kubelet, not a crash""",
   "lang": "bash"},
  {"name": "Debugging a pod that will not start",
   "body": "Almost every pod problem is one of five states, and each has one command that settles it. Pending means the scheduler could not place it, and the events say why: insufficient cpu, no node matched the selector, or an unbound PersistentVolumeClaim. ImagePullBackOff and ErrImagePull mean the node cannot fetch the image: a wrong tag, a private registry without an imagePullSecret, or a rate limit. CrashLoopBackOff means the container started and exited, and kubectl logs --previous is where the reason is, because the current container may be too young to have logged anything. Running but never ready means the readiness probe is failing, which is a different investigation. A pod that is Running with the wrong behaviour is a logs and exec problem, and a pod with no shell needs an ephemeral container. kubectl describe is the single most useful command in the tool, because its Events section is the scheduler, the kubelet and the controllers all telling you what they tried.",
   "code": r"""kubectl get pods
# NAME                   READY   STATUS             RESTARTS   AGE
# api-5c8b9f7d4-abcde    0/1     Pending            0          2m
# api-5c8b9f7d4-fghij    0/1     ImagePullBackOff   0          2m
# api-5c8b9f7d4-klmno    0/1     CrashLoopBackOff   5          4m

# 1. Pending: the scheduler says why in Events
kubectl describe pod api-5c8b9f7d4-abcde | tail -6
# Warning  FailedScheduling  0/6 nodes are available: 6 Insufficient cpu.

# 2. Image pull: the registry said no
kubectl describe pod api-5c8b9f7d4-fghij | tail -4
# Warning  Failed   Failed to pull image "registry.example.com/api:1.5.0": not found

# 3. Crash loop: the previous container's output is the evidence
kubectl logs api-5c8b9f7d4-klmno --previous --tail=20
# Error: Cannot find module '/app/dist/server.js'

# 4. Running but not ready: the probe, not the app
kubectl describe pod api-5c8b9f7d4-pqrst | grep -i "readiness probe"

# 5. Running and wrong: get in, or attach a debug container
kubectl exec -it api-5c8b9f7d4-pqrst -- sh
kubectl debug -it api-5c8b9f7d4-pqrst --image=busybox --target=app -- sh

# the whole namespace in one line, ordered by time
kubectl get events --sort-by=.lastTimestamp -o custom-columns=TIME:.lastTimestamp,REASON:.reason,OBJ:.involvedObject.name,MSG:.message | tail -12""",
   "lang": "bash"},
  {'name': 'Ingress and ingress controllers: one entry point for HTTP',
   'body': 'A Service of type LoadBalancer gives one cloud load balancer per service, which is expensive and unmanageable past a handful. An Ingress is a routing rule set: host and path to Service, plus TLS, evaluated by an ingress controller that is itself a pod with a Service of its own. The controller is the part people forget, because the Ingress object does nothing on its own. Three things to check when traffic does not arrive: the controller is running and is the one the cluster expects, the Ingress class matches it, and the Service it points at has endpoints. TLS lives in a Secret named by the Ingress, and cert-manager is what usually fills that Secret. A missing annotation on the controller, an unready endpoint, or a certificate in the wrong namespace accounts for most of the 503s people blame on Kubernetes.',
   'lang': 'yaml',
   'code': r"""apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api
  annotations:
    nginx.ingress.kubernetes.io/proxy-body-size: "8m"
spec:
  ingressClassName: nginx
  tls:
    - hosts: ["api.example.com"]
      secretName: api-tls          # filled by cert-manager, or by hand
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api
                port:
                  number: 80
---
# the two commands that explain most "ingress returns 503"
# kubectl get ingress api -o wide          -> ADDRESS empty means no controller
# kubectl get endpoints api                -> no endpoints means no ready pod"""},
  {'name': 'Autoscaling: HPA on the pod, cluster autoscaler on the node',
   'body': 'Two autoscalers work at different layers and both are needed. The HorizontalPodAutoscaler changes the replica count of a workload from a metric, and it needs a metrics source such as metrics-server, plus requests set on the containers, because a percentage of nothing is not a target. The cluster autoscaler adds or removes nodes when pods cannot be scheduled or nodes sit idle, which is the layer people forget until a scale up sits Pending. Scaling on CPU is the default and a poor fit for a queue worker, where the right signal is queue depth, exported as a custom metric. Two habits: a minReplicas above zero for anything user facing, so a cold start is not the first user problem, and a scale down policy that does not remove a node a minute after a spike.',
   'lang': 'yaml',
   'code': r"""apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300   # do not drop replicas on a 30s dip
---
# a pod stuck in Pending with "0/3 nodes available" is a cluster autoscaler
# question, not an HPA one: the replicas were created and no node can take them"""},
  {'name': 'RBAC and service accounts: who the pod is',
   'body': 'Every pod runs as a service account, and the default one is mounted with a token unless you turn that off. RBAC is the authorisation layer: a Role is a set of verbs on resources in a namespace, a ClusterRole is the same across the cluster, and a RoleBinding or ClusterRoleBinding grants one to a subject, which for a workload is a service account. The mistake that matters is a workload that does not call the API at all carrying a token that can list pods, because the token is then a credential for anyone who gets code execution in the container. Set automountServiceAccountToken to false where it is not needed, scope the verbs to the resource names the controller actually touches, and never bind cluster-admin to a service account to make an operator work. Check what a pod can do with kubectl auth can-i, as the service account, before shipping it.',
   'lang': 'yaml',
   'code': r"""apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-job
  namespace: prod
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-job-reads-config
  namespace: prod
subjects:
  - kind: ServiceAccount
    name: report-job
    namespace: prod
roleRef:
  kind: Role
  name: read-one-configmap
  apiGroup: rbac.authorization.k8s.io
---
# kubectl auth can-i list pods --as=system:serviceaccount:prod:report-job
# no"""},
  {'name': 'Network policies: a default deny that is real',
   'body': 'A cluster network is flat by default: any pod can reach any other pod, which means a compromised front end can talk to the database. A NetworkPolicy is a firewall rule set evaluated by the CNI plugin, and the first one to apply is a default deny for ingress in a namespace, because until a policy selects a pod, all traffic is allowed. Policies are additive, so the allow rules come after. Egress needs its own policy, and it is the one people skip, which leaves a pod free to reach the internet. Two caveats: the policy does nothing if the CNI plugin does not implement it, so test with a real connection rather than reading the manifest, and DNS egress must be allowed explicitly or every name lookup fails and the symptom looks like a broken application.',
   'lang': 'yaml',
   'code': r"""apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: prod
spec:
  podSelector: {}                    # every pod in the namespace
  policyTypes: ["Ingress"]
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-ingress-only
  namespace: prod
spec:
  podSelector:
    matchLabels: { app: api }
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels: { kubernetes.io/metadata.name: ingress-nginx }
      ports:
        - port: 8080
---
# test it, because a CNI that ignores policy leaves everything open:
# kubectl run tmp --rm -it --image=busybox -- wget -qO- --timeout=2 http://api:8080"""},
  {'name': 'Persistent volumes, storage classes and reclaim policy',
   'body': 'A container filesystem dies with the pod, so anything that must outlive a restart needs a volume. A PersistentVolumeClaim asks for storage with a size, an access mode and optionally a storage class, and a provisioner creates the PersistentVolume behind it. Three fields decide what happens later. The access mode: ReadWriteOnce is one node, not one pod, which surprises people who expect it to mean one writer. The storage class parameters, which decide the disk type and the IOPS you get. And the reclaim policy, because a Delete class destroys the volume when the claim is deleted, which is the difference between a redeploy and a data loss incident. A StatefulSet gives each replica its own claim through a template, which is why databases run as StatefulSets rather than Deployments. Backups are still yours to arrange, since a volume is not a backup.',
   'lang': 'yaml',
   'code': r"""apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: pg-data
spec:
  accessModes: ["ReadWriteOnce"]     # one node at a time, not one pod
  storageClassName: gp3
  resources:
    requests:
      storage: 50Gi
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: pg
spec:
  serviceName: pg
  replicas: 1
  selector:
    matchLabels: { app: pg }
  template:
    metadata:
      labels: { app: pg }
    spec:
      containers:
        - name: pg
          image: postgres:16
          volumeMounts:
            - name: data
              mountPath: /var/lib/postgresql/data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: gp3
        resources:
          requests:
            storage: 50Gi
---
# deleting the StatefulSet keeps the claim; deleting the claim may delete the
# disk, depending on the storage class reclaim policy. Check it before you do."""},
  {'name': 'Scheduling: affinity, taints and tolerations',
   'body': 'The scheduler places a pod on a node that satisfies its requests and its constraints. nodeSelector is the simple form: a label must match. Node affinity is the expressive form, with required and preferred rules, so a pod can ask for a zone or a GPU and tolerate a fallback. Taints work the other way: a node says it repels pods unless they carry a matching toleration, which is how a GPU node, a spot node or a dedicated team node stays reserved. Pod anti-affinity is what spreads replicas across zones so one zone failure does not take every replica, and topologySpreadConstraints is the newer, clearer way to say the same thing. The failure mode to know is a pod that is Pending with no events beyond a failed scheduling message: read the reason, because it names the constraint that could not be satisfied, and that is usually a request larger than any node.',
   'lang': 'yaml',
   'code': r"""apiVersion: v1
kind: Pod
metadata:
  name: api
spec:
  nodeSelector:
    kubernetes.io/arch: amd64
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values: ["ap-south-1a", "ap-south-1b"]
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          podAffinityTerm:
            labelSelector:
              matchLabels: { app: api }
            topologyKey: kubernetes.io/hostname
  tolerations:
    - key: dedicated
      operator: Equal
      value: gpu
      effect: NoSchedule
  containers:
    - name: api
      image: registry.example.com/api:1.4.0
---
# kubectl describe pod api | sed -n '/Events/,$p'   -> why it did not fit"""},
  {'name': 'Helm and Kustomize: two ways to say the same thing',
   'body': 'A raw manifest set cannot be reused across environments without editing it, so two tools exist and they disagree about how. Helm is a template engine with a package: values are substituted into templates, releases are versioned in the cluster, and a chart can be shared. Kustomize is an overlay system with no templating: a base directory plus an overlay per environment that patches it, which keeps the output valid YAML and reviewable as a diff. Helm wins when you distribute software to other teams; Kustomize wins when you own the software and want three environments with small differences. Both solve the same problem and both can be read by a person, which is the test: if a reviewer cannot see what will be applied from the pull request, the abstraction is costing more than it saves. Argo CD and Flux render either one, so the choice does not lock you out of GitOps.',
   'lang': 'yaml',
   'code': r"""# kustomize: base plus a patch, no templating
# base/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 1
  selector:
    matchLabels: { app: api }
  template:
    metadata:
      labels: { app: api }
    spec:
      containers:
        - name: api
          image: registry.example.com/api:latest
---
# overlays/prod/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - patch: |-
      - op: replace
        path: /spec/replicas
        value: 6
images:
  - name: registry.example.com/api
    newTag: 1.4.0
---
# kubectl kustomize overlays/prod   -> the exact objects that will be applied"""},
  {'name': 'Operators and CRDs: extending the API',
   'body': 'A custom resource definition adds a new kind to the API server, so kubectl can store and validate objects Kubernetes does not know about. An operator is a controller that watches those objects and reconciles the real world to match, which is the same loop as the built in controllers applied to your domain: a Postgres object becomes a StatefulSet, a backup schedule and a Service. The pattern earns its keep when the operational knowledge is genuinely complex and repeatable, such as a database with failover, or a certificate lifecycle. It is overkill for deploying one Deployment. The cost is real: an operator is code you now run with cluster permissions, and a bug in its reconcile loop can delete data, so read what it does on delete and on upgrade before installing it, and pin the version.',
   'lang': 'yaml',
   'code': r"""apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: databases.example.com
spec:
  group: example.com
  scope: Namespaced
  names:
    kind: Database
    plural: databases
    singular: database
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                engine: { type: string, enum: ["postgres", "mysql"] }
                size: { type: string }
---
apiVersion: example.com/v1
kind: Database
metadata:
  name: orders
spec:
  engine: postgres
  size: 50Gi
---
# the operator turns this into a StatefulSet, a Service and a backup schedule,
# and its reconcile loop is what repairs drift"""},
  {'name': 'Pod disruption budgets: staying up during a drain',
   'body': 'A node drain, a cluster upgrade and a scale down all evict pods, and without a budget the eviction takes every replica at once because nothing tells the API server how many must stay up. A PodDisruptionBudget says it: minAvailable as a number or a percentage, or maxUnavailable. Only voluntary disruptions respect it, which means a drain waits rather than killing pods, and an eviction that cannot proceed blocks until a pod becomes ready again. Two mistakes are common. A budget with minAvailable equal to the replica count makes every drain hang forever, which is worse than a short outage during maintenance. And a budget on a workload with one replica is a promise the cluster cannot keep, so the fix is more replicas, not a budget. Pair the budget with a readiness probe that is honest, because the budget counts ready pods.',
   'lang': 'yaml',
   'code': r"""apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api
spec:
  minAvailable: 75%          # 3 of 4 replicas must stay ready
  selector:
    matchLabels: { app: api }
---
# the drain that respects it, and what it looks like when the budget blocks
# kubectl drain node-1 --ignore-daemonsets --delete-emptydir-data
# evicting pod prod/api-7d9f4c8b6-x2k9p : Cannot evict pod as it would violate
# the pod disruption budget"""},
  {'name': 'Pod security: what a container is allowed to do',
   'body': 'A container that runs as root with a writable root filesystem and the default capabilities is a container that turns an application bug into a node compromise. Pod Security Standards define three levels, privileged, baseline and restricted, and the admission controller enforces them per namespace with a label, which is how a cluster states its policy instead of hoping. The settings that do most of the work are runAsNonRoot, readOnlyRootFilesystem, allowPrivilegeEscalation false, and dropping all capabilities. A read only root filesystem forces the application to declare its writable paths, which is usually a good design conversation. Enforce in a new namespace first, audit in the existing ones, and read the violations before switching to enforce, because a workload that needs a capability will fail closed and loudly.',
   'lang': 'yaml',
   'code': r"""apiVersion: v1
kind: Namespace
metadata:
  name: prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: Pod
metadata:
  name: api
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: { type: RuntimeDefault }
  containers:
    - name: api
      image: registry.example.com/api:1.4.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir: {}"""},
  {'name': 'Cluster upgrades, and the version skew that breaks them',
   'body': 'A cluster upgrade is a sequence, not a switch: the control plane first, then the nodes, one at a time, with the workloads drained and rescheduled by the same mechanics as any maintenance. Kubernetes supports a limited version skew between the control plane and the kubelet, and a limited skew between the API server and the client libraries, so the upgrade order is defined by the project rather than by preference. The work that makes it boring is done in advance: every workload has more than one replica and a disruption budget, every manifest is free of removed API versions, and the add-ons, the CNI, the ingress controller and the operators are checked for compatibility with the target version. A deprecated API is the classic failure, because a manifest that applied last month is rejected after the upgrade, and the fix is a migration done before the maintenance window rather than during it.',
   'lang': 'bash',
   'code': r"""# 1. what will break: any object using an API version that is going away
kubectl api-resources --verbs=list --namespaced -o name | while read -r r; do
  kubectl get "$r" -A -o json 2>/dev/null |
    jq -r '.items[]? | select(.apiVersion | test("extensions/v1beta1|apps/v1beta")) | .kind + "/" + .metadata.name'
done | sort -u

# 2. drain one node at a time, respecting disruption budgets
kubectl drain node-1 --ignore-daemonsets --delete-emptydir-data
kubectl uncordon node-1

# 3. confirm the skew: the kubelet may be one minor behind the API server,
#    never ahead, and client libraries follow the same rule
kubectl version -o json | jq -r '.serverVersion.gitVersion'
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.nodeInfo.kubeletVersion}{"\n"}{end}'"""},
],
}

PAGE["worked"] = [
 {"title": "Pending forever: the pod no node could fit",
  "problem": "A new worker deployment is created and every pod sits in Pending. The image is fine, the manifest applied cleanly, and the cluster has six nodes with plenty of memory free. Nothing in the application logs exists to look at.",
  "steps": [
   {"text": "Read the pod state and the events, which is where the scheduler writes its reasoning.",
    "code": r"""kubectl get pods -l app=worker
# NAME                      READY   STATUS    RESTARTS   AGE
# worker-6b8f7d9c4-2xk9p    0/1     Pending   0          3m
# worker-6b8f7d9c4-h7lqm    0/1     Pending   0          3m

kubectl describe pod worker-6b8f7d9c4-2xk9p | tail -8
# Events:
#   Warning  FailedScheduling  default-scheduler  0/6 nodes are available:
#   6 Insufficient cpu. preemption: 0/6 nodes are available: 6 No preemption victims found.""",
    "lang": "bash"},
   {"text": "Compare what the pod asked for with what the nodes have left. Requests, not usage, decide placement.",
    "code": r"""kubectl get pod worker-6b8f7d9c4-2xk9p -o jsonpath='{.spec.containers[0].resources}{"\n"}'
# {"requests":{"cpu":"4","memory":"2Gi"}}

kubectl describe nodes | grep -A5 "Allocated resources" | head -12
# Allocated resources:
#   Resource   Requests     Limits
#   cpu        3600m (90%)  6 (150%)
#   memory     9Gi (56%)    12Gi (75%)
# each node has 4 cores, 3.6 of them already promised to other pods""",
    "lang": "bash"},
   {"text": "Confirm the arithmetic rather than guessing: 4 cores requested against 400m free is unschedulable on every node.",
    "code": r"""kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEM:.status.allocatable.memory
# NAME     CPU   MEM
# node-1   4     16Gi
# node-2   4     16Gi

# 6 nodes x 400m free = 2.4 cores total, and one pod wants 4""",
    "lang": "bash"},
   {"text": "Fix the request to the measured usage, not to a number someone liked. Measure under load first.",
    "code": r"""kubectl top pod -l app=worker
# NAME                      CPU(cores)   MEMORY(bytes)
# worker-old-5f7c8d9b4-abc   85m          410Mi
# worker-old-5f7c8d9b4-def   91m          428Mi

# a worker that uses 90m does not need 4 cores reserved
resources:
  requests: {cpu: 200m, memory: 512Mi}
  limits:   {cpu: "2",  memory: 1Gi}""",
    "lang": "bash"},
   {"text": "Apply and watch the scheduler place them, then check that the cluster is not now over-committed in a way that breaks the next deploy.",
    "code": r"""kubectl apply -f worker.yaml
kubectl rollout status deploy/worker
# deployment "worker" successfully rolled out

kubectl get pods -l app=worker -o wide
# worker-7f9c4b8d6-abcde   1/1  Running   node-2
# worker-7f9c4b8d6-fghij   1/1  Running   node-5""",
    "lang": "bash"},
   {"text": "Add the guard rail that would have caught it at review time: a LimitRange in the namespace, and an alert on nodes above 85 percent allocated.",
    "code": r"""apiVersion: v1
kind: LimitRange
metadata: {name: defaults, namespace: team-a}
spec:
  limits:
    - default: {cpu: "1", memory: 1Gi}
      defaultRequest: {cpu: 200m, memory: 256Mi}
      max: {cpu: "4", memory: 8Gi}

# alert: kube_node_status_allocated_cpu / kube_node_status_capacity_cpu > 0.85""",
    "lang": "bash"}],
  "final": "A placement decision read from the scheduler's own events, a request set from measured usage, and a namespace default so the next oversized pod is caught before it is deployed."},
 {"title": "CrashLoopBackOff after a config change",
  "problem": "An API was working. A config change was applied to the ConfigMap, the deployment was restarted, and now the pods alternate between CreateContainerConfigError and CrashLoopBackOff. The ConfigMap edit is the only change, and it looks correct in the file.",
  "steps": [
   {"text": "Distinguish the two states first: one means the container never started, the other means it started and exited.",
    "code": r"""kubectl get pods -l app=api
# NAME                   READY   STATUS                       RESTARTS   AGE
# api-5c8b9f7d4-abcde    0/1     CreateContainerConfigError   0          90s
# api-5c8b9f7d4-fghij    0/1     CrashLoopBackOff             4          3m""",
    "lang": "bash"},
   {"text": "For the container that never started, describe shows the missing key by name.",
    "code": r"""kubectl describe pod api-5c8b9f7d4-abcde | tail -5
# Warning  Failed   Error: couldn't find key DATABASE_POOL in ConfigMap default/api-config

kubectl get cm api-config -o jsonpath='{.data}' | tr ',' '\n'
# {"LOG_LEVEL":"info"
#  "DB_POOL_SIZE":"10"        <- the key is DB_POOL_SIZE, the manifest asks for DATABASE_POOL""",
    "lang": "bash"},
   {"text": "For the container that started and exited, the previous container's logs are the only evidence, because the current one may be seconds old.",
    "code": r"""kubectl logs api-5c8b9f7d4-fghij --previous --tail=15
# Error: getaddrinfo ENOTFOUND db-primary
#     at GetAddrInfoReqWrap.onlookup [as oncomplete]
# exit code 1

kubectl get cm api-config -o jsonpath='{.data.DB_HOST}{"\n"}'
# db-primary
kubectl get svc | grep db
# db-postgres   ClusterIP   10.96.3.14  5432/TCP""",
    "lang": "bash"},
   {"text": "Fix both causes at the source, and stop hand-editing a ConfigMap that a release is supposed to own.",
    "code": r"""# in the repo, next to the deployment it belongs to
configMapGenerator:
  - name: api-config
    literals:
      - LOG_LEVEL=info
      - DB_POOL_SIZE=10
      - DB_HOST=db-postgres.default.svc.cluster.local

kubectl apply -k overlays/staging
kubectl rollout status deploy/api""",
    "lang": "bash"},
   {"text": "Make the pod fail early and clearly on a missing variable instead of half starting, so the next one is obvious in the logs rather than in the events.",
    "code": r"""// fail fast, at boot, with the name of what is missing
for (const key of ["DB_HOST", "DB_POOL_SIZE", "LOG_LEVEL"]) {
  if (!process.env[key]) { console.error(`missing env ${key}`); process.exit(78); }
}
// exit 78 is EX_CONFIG, and it shows up in the pod status as Error""",
    "lang": "bash"},
   {"text": "Verify with the pod states that were failing, and check the restart count is zero after a day, not just after a minute.",
    "code": r"""kubectl get pods -l app=api
# api-6d7f8c9b5-abcde   1/1   Running   0   22h
# api-6d7f8c9b5-fghij   1/1   Running   0   22h""",
    "lang": "bash"}],
  "final": "Two failures separated by their pod state, each diagnosed with the command that owns it, and a config path that fails at boot with the missing key's name."},
]

PAGE["worked"].extend([
 {"title": "The Service that answers nothing",
  "problem": "A service was moved into a new namespace and now every call to it times out. The pods are Running and ready, the Service exists, and a curl from another pod hangs until the client gives up. Nothing in the application logs shows a request arriving.",
  "steps": [
   {"text": "Check the endpoints first. If the list is empty, no traffic is being sent anywhere and the application is not involved.",
    "code": r"""kubectl get svc api -n team-b
# NAME  TYPE        CLUSTER-IP     PORT(S)   AGE
# api   ClusterIP   10.96.14.203   80/TCP    11m

kubectl get endpoints api -n team-b
# NAME  ENDPOINTS   AGE
# api   <none>      11m""",
    "lang": "bash"},
   {"text": "Compare the selector with the labels on the pods. A one character difference is the usual answer.",
    "code": r"""kubectl describe svc api -n team-b | grep Selector
# Selector:          app=api,tier=web

kubectl get pods -n team-b --show-labels
# api-5c8b9f7d4-abcde  1/1  Running  app=api,tier=backend,pod-template-hash=5c8b9f7d4""",
    "lang": "bash"},
   {"text": "Fix the selector in the manifest, not with a patch on the live object, so the next apply does not revert it.",
    "code": r"""# service.yaml
spec:
  selector:
    app: api
    tier: backend

kubectl apply -f service.yaml -n team-b
kubectl get endpoints api -n team-b
# NAME  ENDPOINTS                        AGE
# api   10.244.2.31:8080,10.244.1.17:8080  12m""",
    "lang": "bash"},
   {"text": "Check the port mapping while you are there, because the next failure is one line below the one you just fixed.",
    "code": r"""kubectl get svc api -n team-b -o jsonpath='{.spec.ports[0]}{"\n"}'
# {"port":80,"targetPort":8080,"protocol":"TCP"}
kubectl exec deploy/api -n team-b -- sh -c 'netstat -tlnp | grep 8080'
# tcp  0  0  :::8080  :::*  LISTEN  1/node
# port 80 on the Service, 8080 in the container: correct""",
    "lang": "bash"},
   {"text": "Prove it end to end from a pod in the same namespace, by name and by IP, so DNS is ruled in or out separately.",
    "code": r"""kubectl run tmp --rm -it --image=busybox -n team-b --restart=Never -- sh -c \
  'nslookup api; wget -qO- --timeout=3 http://api/health'
# Name:  api.team-b.svc.cluster.local
# Address: 10.96.14.203
# ok""",
    "lang": "bash"},
   {"text": "Add the check that would have caught it in CI: a test that applies the manifests and asserts every Service has endpoints.",
    "code": r"""kubectl apply -f k8s/ --dry-run=server >/dev/null
for s in $(kubectl get svc -o jsonpath='{.items[*].metadata.name}'); do
  n=$(kubectl get endpoints "$s" -o jsonpath='{.subsets[*].addresses[*].ip}' | wc -w)
  [ "$n" -eq 0 ] && echo "no endpoints: $s" && exit 1
done""",
    "lang": "bash"}],
  "final": "An empty endpoint list read as a selector problem rather than an application problem, a fix in the manifest, and a CI check that fails the next one."},
 {"title": "OOMKilled at 512Mi every forty minutes",
  "problem": "One deployment restarts about every forty minutes. The pod status alternates between Running and CrashLoopBackOff, the application logs show nothing wrong, and the only clue is a restart count that keeps climbing while traffic is flat.",
  "steps": [
   {"text": "Read the last state. OOMKilled with exit 137 is the kernel, not a crash, and it names the limit as the suspect.",
    "code": r"""kubectl get pods -l app=api
# api-7d9f4c8b6-abcde   1/1   Running   11   6h

kubectl describe pod api-7d9f4c8b6-abcde | grep -A3 "Last State"
# Last State:  Terminated
#   Reason:    OOMKilled
#   Exit Code: 137

kubectl get pod api-7d9f4c8b6-abcde -o jsonpath='{.spec.containers[0].resources.limits}{"\n"}'
# {"cpu":"1","memory":"512Mi"}""",
    "lang": "bash"},
   {"text": "Watch the memory against the limit, which tells you whether it is a spike or a climb.",
    "code": r"""kubectl top pod -l app=api --containers
# POD                    NAME  CPU(cores)  MEMORY(bytes)
# api-7d9f4c8b6-abcde    api   31m         498Mi

# over ten minutes: 220Mi, 290Mi, 361Mi, 430Mi, 498Mi, killed
# a climb, not a spike, so something is retained""",
    "lang": "bash"},
   {"text": "Get the profile from inside the process rather than guessing from the outside.",
    "code": r"""kubectl exec api-7d9f4c8b6-abcde -- node --expose-gc -e \
  'const m=process.memoryUsage(); console.log(JSON.stringify({rss:m.rss,heap:m.heapUsed}))'
# {"rss":521748480,"heap":389234688}

# and the metric that shows the shape over time, from the app itself
# process_resident_memory_bytes{container="api"} climbing 12MB per hour""",
    "lang": "bash"},
   {"text": "Fix the retention, then set the limit from measured peak plus headroom, not from a number that fit last year.",
    "code": r"""// the leak: an unbounded map keyed by request id, never deleted
const seen = new Map();
app.use((req, res, next) => { seen.set(req.id, Date.now()); next(); });

// a bounded structure with eviction
const seen = new LRUCache({ max: 10_000 });

resources:
  requests: {cpu: 250m, memory: 384Mi}
  limits:   {cpu: "1",  memory: 768Mi}     # measured peak 610Mi + 25%""",
    "lang": "bash"},
   {"text": "Verify over a full cycle, not a few minutes, because the failure had a forty minute period.",
    "code": r"""kubectl rollout status deploy/api
kubectl get pods -l app=api
# api-9f8c7b6d5-abcde   1/1   Running   0   26h
kubectl top pod -l app=api
# api-9f8c7b6d5-abcde   28m   402Mi        <- flat after 26 hours""",
    "lang": "bash"},
   {"text": "Add the alert on the cause: restarts, and memory as a fraction of the limit, rather than only on availability.",
    "code": r"""# alert 1: kube_pod_container_status_restarts_total increase over 1h > 0
# alert 2: container_memory_working_set_bytes / container_spec_memory_limit_bytes > 0.85
# alert 3: kube_pod_container_status_last_terminated_reason{reason="OOMKilled"} > 0""",
    "lang": "bash"}],
  "final": "A kernel kill read as a limit problem, a leak found by watching the shape of memory rather than the last log line, and a limit derived from a measurement."},
])

PAGE["mistakes"] = [
{'title': 'A service account with more permission than the pod needs',
   'wrong': 'bind cluster-admin to the default service account to make an operator work',
   'right': 'a dedicated service account, automount off where unused, verbs scoped to the resource names',
   'why': 'The token is a credential inside the container, so any code execution in the app becomes API access to the cluster. You catch it with kubectl auth can-i --as against the service account, and by checking which pods still mount a token they never use.'},
  {'title': 'Assuming the network is private because it is a cluster',
   'wrong': 'no NetworkPolicy, so every pod can reach every other pod',
   'right': 'a default deny per namespace, then explicit allows for the paths that exist',
   'why': 'The flat network means a compromised front end can talk straight to the database, and nothing in the manifest says so. You catch it by opening a connection from a pod that should not reach the database, and the policy only counts if the CNI enforces it.'},
  {'title': 'Forgetting egress and DNS in a network policy',
   'wrong': 'a default deny on ingress and egress with no DNS allow',
   'right': 'an explicit allow to kube-dns on port 53 and to the endpoints the app calls',
   'why': 'Every name lookup starts failing, and the application error looks like a broken dependency rather than a firewall. You catch it in the first minute after applying the policy, which is why it is applied in staging first.'},
  {'title': 'Treating ReadWriteOnce as one writer',
   'wrong': 'two replicas mounting the same ReadWriteOnce claim for a shared write',
   'right': 'one writer, or a storage class with the access mode that actually supports many',
   'why': 'ReadWriteOnce is a node level guarantee, so two pods on the same node can both write and corrupt the file, which is worse than an error. You catch it as corrupted data under a rollout. Use a StatefulSet with a claim per replica, or an object store.'},
  {'title': 'A storage class that deletes the disk',
   'wrong': 'deleting the claim to clean up, on a class with a Delete reclaim policy',
   'right': 'a Retain policy for data, plus a backup that is not the volume',
   'why': 'The volume goes with the claim, and there is no undelete. You catch it after the fact, once. Check the reclaim policy before the first stateful workload, and test a restore rather than assuming the snapshot works.'},
  {'title': 'An HPA with no resource requests',
   'wrong': 'target 70% CPU on a container that declares no requests',
   'right': 'requests set on every container, and a metric that reflects the work',
   'why': 'A percentage of an unset request is undefined, so the HPA reports unknown metrics and does nothing while latency climbs. You catch it in kubectl describe hpa, where the target shows as unknown. For a queue worker, scale on queue depth instead.'},
  {'title': 'Scaling pods without a node autoscaler',
   'wrong': 'raise maxReplicas and watch the new pods sit Pending',
   'right': 'a cluster autoscaler, plus node capacity that the requests can actually fit',
   'why': 'The HPA creates pods and the scheduler has nowhere to put them, so the scale up does nothing and the event says no node had capacity. You catch it in the Pending pod events, and the fix is the layer above the pod.'},
  {'title': 'A disruption budget that blocks every drain',
   'wrong': 'minAvailable equal to the replica count',
   'right': 'a budget with headroom, and at least one replica that can move',
   'why': 'The drain waits forever, the node upgrade stalls, and the maintenance window is missed for a workload that could have tolerated one pod moving. You catch it in a drain rehearsal. A budget on a single replica workload is a promise the cluster cannot keep.'},
  {'title': 'Enforcing restricted pod security in one step',
   'wrong': 'label every existing namespace enforce=restricted on a Friday',
   'right': 'audit and warn first, read the violations, then enforce per namespace',
   'why': 'Workloads that need a capability or a writable root filesystem fail closed, and the rollout that would fix them cannot start. You catch it as a wall of rejected pods. Audit mode tells you exactly which workloads will fail before anything stops.'},
  {'title': 'Upgrading a cluster with deprecated APIs in the manifests',
   'wrong': 'upgrade the control plane and find half the objects rejected',
   'right': 'list what uses a removed API version, migrate it, then upgrade',
   'why': 'A manifest that applied last month fails after the upgrade, and the failure lands inside the maintenance window. You catch it by scanning for removed API versions beforehand, which is a ten minute job that turns the upgrade into a formality.'},
  {'title': 'Hand editing a live object and calling it configuration',
   'wrong': 'kubectl edit deployment on the cluster during an incident',
   'right': 'the change in the repository, applied by the same path as every other change',
   'why': 'The next apply reverts the edit or, worse, keeps it and nobody knows why the cluster differs from the repository. You catch it in a drift check. Keep kubectl for reading and for break glass, and record the break glass when you use it.'},
 {"title": "No requests, so the scheduler is blind and the kubelet evicts you first",
  "wrong": r"""containers:
  - name: api
    image: registry.example.com/api:1.4.0
    # no resources block at all""",
  "right": r"""containers:
  - name: api
    image: registry.example.com/api:1.4.0
    resources:
      requests: {cpu: 250m, memory: 384Mi}
      limits:   {cpu: "1",  memory: 768Mi}""",
  "why": "Without a request the scheduler treats the pod as taking no space, so it packs pods onto nodes until they are genuinely full, and the first symptom is a node that cannot start anything new. Without a limit the pod is BestEffort, which means it is the first thing the kubelet kills when the node comes under memory pressure, and it can also take the node down on its own. You find it as pods that are always the ones evicted during a busy hour, or as a node with 100 percent of its pods evicted while one process used all the memory. Set a request from measured usage, set a memory limit above the observed peak, and let a LimitRange provide defaults for anything that forgets."},
 {"title": "A liveness probe that checks the database",
  "wrong": r"""livenessProbe:
  httpGet: {path: /health, port: 8080}
  periodSeconds: 5
  failureThreshold: 2
# and /health runs select 1 against the database""",
  "right": r"""livenessProbe:                 # the process, nothing else
  httpGet: {path: /healthz, port: 8080}
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 6
readinessProbe:                # can it serve right now, dependencies included
  httpGet: {path: /readyz, port: 8080}
  periodSeconds: 5
  failureThreshold: 3""",
  "why": "A liveness failure restarts the container. If the probe depends on a shared database, a thirty second database blip restarts every pod of every service that uses it, at the same time, and the restart storm outlasts the blip. Readiness failures remove a pod from the endpoints and do not restart anything, which is the correct response to a dependency being unavailable. You find it as a restart count that spikes across unrelated services whenever the database hiccups. Keep liveness to a process check with no external calls, put dependency checks in readiness, and give the liveness probe a failure threshold in the minutes rather than seconds."},
 {"title": "Fixing a live pod by hand",
  "wrong": r"""kubectl exec -it api-7d9f4c8b6-abcde -- sh
# apt-get install curl, edit /app/config.yaml, restart the process by hand
kubectl edit pod api-7d9f4c8b6-abcde""",
  "right": r"""kubectl edit deploy/api          # or better, change the manifest and apply it
kubectl rollout status deploy/api
# and if the change must be temporary, write it down and undo it in the same day""",
  "why": "A pod is disposable by design: the next node drain, eviction or rollout deletes it and your hand edits go with it, which means the fix disappears at the worst moment and nobody knows it was ever there. kubectl edit on a pod also fails for most fields, because the pod spec is largely immutable. You find it as a bug that only appears after a deploy, or as a config that works until the pod moves. Change the Deployment, the ConfigMap or the image, apply it, and let the rollout replace the pods; keep the drill-down commands for diagnosis, not repair."},
 {"title": "Secrets in a YAML file in git",
  "wrong": r"""apiVersion: v1
kind: Secret
metadata: {name: api-secrets}
data:
  DB_PASSWORD: aHVudGVyMg==      # base64 of a real password, committed""",
  "right": r"""# the manifest references a name, and a controller fills it from a real store
externalSecrets:
  - secretKey: DB_PASSWORD
    remoteRef: {key: prod/api, property: db_password}

# or sealed-secrets, which encrypts to a key only the cluster can read""",
  "why": "base64 is encoding, not encryption: anyone with read access to the repository has the password, and rotating it does not remove the old value from git history. Inside the cluster, anyone with get on secrets in the namespace can read it too, so a leaked service account token is a leaked password. You find it in a repository audit, or when a credential that was rotated still works. Keep secrets out of the repository, pull them at deploy time from a secret manager, restrict get on secrets with RBAC, turn on encryption at rest for etcd, and rotate anything that was ever committed."},
 {"title": "Deploying :latest with imagePullPolicy Always",
  "wrong": r"""image: registry.example.com/api:latest
imagePullPolicy: Always""",
  "right": r"""image: registry.example.com/api@sha256:9b2f0c1d...
# tag as a label, digest as the identity
image: registry.example.com/api:1.4.0@sha256:9b2f0c1d...""",
  "why": "A tag is a pointer and Always means every new pod resolves it again, so a pod that restarts at 3am can come up on a different image than the one that was tested, with no deploy event and no diff. The reverse combination, latest with IfNotPresent, is worse: some nodes run the old image and some run the new one, and the bug appears on one replica in three. You find it as behaviour that differs between pods of the same deployment, or as a rollback that does not roll anything back. Deploy a digest, tag for humans, and let the manifest show which exact image is running."},
]

PAGE["interview"] = [
{'q': 'What is the difference between an Ingress and an ingress controller?',
   'a': 'The Ingress is a routing rule object: host and path to a Service, plus TLS. The controller is the pod that watches those objects and configures a real proxy, so an Ingress with no controller does nothing. When traffic does not arrive I check three things in order: the controller is running, the ingress class matches, and the target Service has ready endpoints.'},
  {'q': 'How does the HPA decide to scale, and what does it need?',
   'a': 'It compares a metric against a target, for example average CPU utilisation against 65 percent, and changes the replica count. It needs a metrics source and resource requests on the containers, because utilisation is a percentage of the request. For a queue worker I use queue depth as a custom metric, since CPU stays low while the work piles up.'},
  {'q': 'What does the cluster autoscaler do that the HPA does not?',
   'a': 'The HPA changes pods, the cluster autoscaler changes nodes. When a scale up leaves pods Pending because no node has room, the cluster autoscaler adds a node, and it removes idle ones when the work is done. A scale up that does nothing is usually this missing layer, and the Pending pod events say so.'},
  {'q': 'How do you give a workload the least permission it needs?',
   'a': 'A dedicated service account, the token not automounted if the app never calls the API, and a Role scoped to the verbs and resource names it touches, bound with a RoleBinding in its namespace. I verify with kubectl auth can-i as that service account, and I never bind cluster-admin to make an operator work.'},
  {'q': 'Why is a NetworkPolicy not enough on its own?',
   'a': 'It is enforced by the CNI plugin, so a cluster whose plugin ignores policy is a cluster with no firewall, and the manifest reads as if it were protected. It is also additive and default allow, so a policy only means something after a default deny. I test it with a real connection from a pod that should be blocked.'},
  {'q': 'What does ReadWriteOnce actually mean?',
   'a': 'It means the volume can be mounted read write by a single node, not by a single pod. Two pods on the same node can both write it and corrupt the data, which is a worse failure than a mount error. For several replicas that each need their own disk, a StatefulSet with a volumeClaimTemplate is the shape.'},
  {'q': 'What decides whether deleting a claim destroys the data?',
   'a': 'The reclaim policy on the storage class. Delete removes the backing disk when the claim goes, Retain keeps it. I use Retain for anything with data and still keep a backup, because a volume is not a backup and a snapshot that has never been restored is a hope.'},
  {'q': 'How do taints and tolerations differ from affinity?',
   'a': 'Affinity is the pod choosing a node, taints are the node repelling pods unless they tolerate it. Taints are how a GPU node or a dedicated team node stays reserved, and affinity is how a pod asks for a zone or spreads replicas. Both end up in the scheduler decision, and a Pending pod event names the one that failed.'},
  {'q': 'Helm or Kustomize?',
   'a': 'Helm when you distribute software to other teams: a chart, values and a versioned release. Kustomize when you own the software and need three environments with small differences: a base plus patches, with no templating. My test is whether a reviewer can see what will be applied from the pull request, because that is what the abstraction is for.'},
  {'q': 'When is an operator the right answer?',
   'a': 'When the operational knowledge is complex and repeatable, such as a database with failover, backups and upgrades, or a certificate lifecycle. It is overkill for deploying one Deployment. The cost is real: it runs with cluster permissions, so I read what it does on delete and on upgrade, and I pin its version.'},
  {'q': 'What does a pod disruption budget protect, and what does it not?',
   'a': 'It protects against voluntary disruption, so a drain or an upgrade waits instead of taking every replica at once. It does nothing for a node that dies, a bad deploy or an OOM kill. A budget set to the full replica count blocks every drain, so it needs headroom, and it needs more than one replica to mean anything.'},
  {'q': 'What do you set to make a container safe to run?',
   'a': 'runAsNonRoot, a fixed uid, readOnlyRootFilesystem with an explicit writable emptyDir, allowPrivilegeEscalation false, all capabilities dropped, and the default seccomp profile. Then the namespace carries the pod security level, so the policy is stated once rather than in every manifest. I enforce in a new namespace first and audit the existing ones before switching.'},
  {'q': 'How do you plan a cluster upgrade?',
   'a': 'Scan for objects using removed API versions, check the CNI, ingress controller and operators against the target version, make sure every workload has more than one replica and a disruption budget, then upgrade the control plane and drain nodes one at a time. The order and the allowed version skew are defined by the project, not chosen by preference.'},
 {"q": "What happens between kubectl apply and a pod running?",
  "a": "The API server authenticates the request, runs admission webhooks, validates the object and writes it to etcd. The Deployment controller sees a new template and creates a ReplicaSet, the ReplicaSet controller creates pods, the scheduler binds each pod to a node with enough unallocated requests, and the kubelet on that node pulls the image, starts the containers and reports status back. Nothing in that chain calls the next step directly: each controller watches for the state it cares about, so the process is a series of independent reconciliations rather than one transaction."},
 {"q": "Why is the unit a pod and not a container?",
  "a": "Because some processes must share a network identity and a lifetime. Containers in a pod share a network namespace, so a sidecar proxy or a log shipper reaches the app on localhost, and they are scheduled together so they land on the same node. The pod is also the unit of scaling and replacement, and it has one IP. The cost is that everything in a pod scales together, which is why a sidecar adds a container to every replica whether or not it needs one."},
 {"q": "Deployment, ReplicaSet, StatefulSet, DaemonSet: what is the difference?",
  "a": "A Deployment manages ReplicaSets and gives you rolling updates and rollback; the ReplicaSet keeps a fixed number of identical pods. A StatefulSet gives each pod a stable name, stable DNS and its own PersistentVolumeClaim, and starts them in order, which is what a database or a queue needs. A DaemonSet runs exactly one pod per node, for things like a log agent or a node exporter. A Job runs to completion and a CronJob schedules that. Choosing wrong shows up as a database pod that loses its data when it is rescheduled, or a log agent that scales to zero."},
 {"q": "How does a Service find pods, and why would it have no endpoints?",
  "a": "The Service has a selector, and the endpoints controller writes the IPs of matching pods that are ready into an Endpoints object, which kube-proxy turns into iptables or IPVS rules on every node. Empty endpoints mean either the selector matches no pod, usually a label typo, or matching pods exist but none is ready, usually a failing readiness probe. The two have completely different fixes, and kubectl get endpoints plus kubectl get pods --show-labels tells them apart in one step."},
 {"q": "What is the difference between a request and a limit, and what happens when you exceed each?",
  "a": "A request is what the scheduler reserves on a node; a limit is what the cgroup enforces at runtime. Exceeding a CPU limit throttles the process, so it gets slower and latency rises with no error. Exceeding a memory limit gets the process killed by the kernel with exit code 137 and restarts it. Requests also set the QoS class: BestEffort with no requests is evicted first under node pressure, Burstable next, and Guaranteed, where requests equal limits, last. Two numbers per container is the minimum, and both should come from measurement."},
 {"q": "A pod shows OOMKilled. How do you tell a leak from a limit that is too low?",
  "a": "Look at the shape over time. kubectl top sampled over minutes, or the container's own memory metric, shows either a climb that ends at the limit, which is retention, or a flat line well under the limit followed by a jump, which is a spike or a burst. Then compare the peak with the limit: if the peak is at 99 percent and the app is stable, the limit is wrong; if it climbs monotonically, the app is holding memory. Fix the retention first, then set the limit from the measured peak with headroom, and watch a full cycle before calling it done."},
 {"q": "Readiness, liveness, startup: which failure does what?",
  "a": "A readiness failure removes the pod from the Service endpoints and restarts nothing, so it is the right probe for a dependency being unavailable. A liveness failure restarts the container, so it should only check the process itself; pointing it at a shared dependency turns a blip into a restart storm. A startup probe disables liveness until it succeeds, which is how a slow starting application gets a generous budget without a liveness probe that is also generous. All three need a failureThreshold and timeout that match the application's real worst case."},
 {"q": "A rollout is stuck at 1 of 3 updated. Walk me through it.",
  "a": "First kubectl rollout status to see it is genuinely waiting rather than slow, then kubectl get pods to see the state of the new ones: Pending means scheduling, ImagePullBackOff means the registry, Running but 0/1 ready means the readiness probe is failing. kubectl describe on a new pod gives the events and the probe failure message, and kubectl logs on it gives the application's reason. The old pods are still serving, so there is no outage yet, and the decision is whether to fix forward with a new image or kubectl rollout undo. If it is a probe that is too strict, the fix is the probe, not a longer timeout on the rollout command."},
 {"q": "How would you ship a change to a running service with no dropped requests?",
  "a": "More than one replica, a readiness probe that only reports ready when the pod can actually serve, and a preStop hook plus a termination grace period so the endpoint is removed before SIGTERM arrives. The app handles SIGTERM by failing readiness, waiting for the load balancer to notice, draining in-flight requests and exiting 0. maxUnavailable 0 with maxSurge 1 keeps capacity during the rollout, and a PodDisruptionBudget keeps voluntary disruptions from taking all replicas at once. Then prove it with a load generator during the rollout and count non-200 responses, because a green rollout is not the same as zero failed requests."},
 {"q": "When would you not use Kubernetes?",
  "a": "When the system is one service and one machine, or when the team is small and the operational surface of a cluster is more than the product can afford. A compose file on a VM, a managed container service that takes an image and a port, or a serverless platform will all get a small team further with less to learn. Kubernetes earns its cost when there are many services, more than one node, a real need for rolling deploys and autoscaling, and someone whose job includes the cluster. The honest interview answer names the cost: upgrades, RBAC, networking, and a debugging model that is harder than ssh."},
]

PAGE["practice"] = [
 {"task": "Run a local cluster, deploy a service with requests, limits and all three probes, then break each one on purpose and write down the symptom you see in kubectl.",
   "good": "A table of what you did, what kubectl showed, and which command told you the cause. A good answer distinguishes Running-but-not-ready from CrashLoopBackOff from Pending, and names the exit code for each. A kind cluster is enough, and the runbook you write is the artifact."},
 {"task": "Take a two replica deployment and prove a rollout with zero failed requests, with a load generator running for the whole rollout.",
   "good": "A request count with zero non-200 responses, the probe and preStop configuration that made it work, and the exit code 0 in the pod's last state. A good answer also shows the failure: remove the preStop hook or the readiness probe and watch the failures appear, so the fix has a control."},
 {"task": "Break a manifest five ways, hand it to someone else, and have them diagnose it using only kubectl, with no access to the source.",
   "good": "Five distinct failures, each with one command that settles it: a bad selector, a missing ConfigMap key, a request no node can satisfy, a wrong image tag, a probe pointing at the wrong port. A good answer shows the diagnosis path, not just the fix, and names what each pod state ruled out."},
]

PAGE["next"] = [
 ("Kubernetes documentation, concepts", "https://kubernetes.io/docs/concepts/"),
 ("kubectl quick reference", "https://kubernetes.io/docs/reference/kubectl/quick-reference/"),
 ("Kubernetes the Hard Way, by Kelsey Hightower", "https://github.com/kelseyhightower/kubernetes-the-hard-way"),
 ("Production best practices, resource management", "https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/"),
]

COMPANY = [
 {"title": "A platform team running forty services on one cluster",
  "context": "Four platform engineers look after a cluster of eighteen nodes shared by nine product teams and forty services. Each team owns a namespace, gets CPU and memory quota, and deploys with a shared Helm chart. The platform team owns the cluster, the ingress, the autoscaler and the upgrade schedule, and it is on call for everything above the namespace line. Most of what goes wrong here is not a service failing: it is one team's change becoming everyone's incident.",
  "flow": [
   {"step": "Every namespace has a quota and a default resource request, so a team cannot starve the cluster by accident and an unset request is impossible.",
    "code": r"""apiVersion: v1
kind: ResourceQuota
metadata: {name: team-a, namespace: team-a}
spec:
  hard: {requests.cpu: "20", requests.memory: 40Gi, pods: "60", services.loadbalancers: "1"}

apiVersion: v1
kind: LimitRange
metadata: {name: defaults, namespace: team-a}
spec:
  limits:
    - default: {cpu: "1", memory: 1Gi}
      defaultRequest: {cpu: 200m, memory: 256Mi}
      max: {cpu: "4", memory: 8Gi}""",
    "lang": "bash"},
   {"step": "Deployments carry the four things that make a rollout safe: replicas, probes, a disruption budget and a grace period.",
    "code": r"""spec:
  replicas: 3
  strategy: {type: RollingUpdate, rollingUpdate: {maxSurge: 1, maxUnavailable: 0}}
  template:
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: api
          readinessProbe: {httpGet: {path: /readyz, port: 8080}, periodSeconds: 5}
          livenessProbe:  {httpGet: {path: /healthz, port: 8080}, failureThreshold: 6}
---
apiVersion: policy/v1
kind: PodDisruptionBudget
spec: {minAvailable: 2, selector: {matchLabels: {app: api}}}""",
    "lang": "bash"},
   {"step": "CI applies a rendered manifest with the image pinned by digest, and the pipeline fails if the rollout does not converge inside its budget.",
    "code": r"""helm template api ./chart --set image.digest=sha256:9b2f0c1d... | kubectl apply -f -
kubectl rollout status deploy/api -n team-a --timeout=180s || {
  kubectl rollout undo deploy/api -n team-a; exit 1; }""",
    "lang": "bash"},
   {"step": "Capacity is the scheduler's decision, so the node pool is sized on unallocated requests and the autoscaler is allowed to add nodes when pods go Pending.",
    "code": r"""kubectl get nodes -o custom-columns=\
NAME:.metadata.name,CPU_REQ:.status.allocatable.cpu,ALLOC:.status.conditions[?(@.type=="Ready")].status
kubectl get pods -A --field-selector=status.phase=Pending
# cluster-autoscaler: scale up when a pod is unschedulable for 30s, down after 10m idle""",
    "lang": "bash"},
   {"step": "Upgrades are a rolling node replacement with a disruption budget on every workload, done in the day, never unattended at night.",
    "code": r"""kubectl drain node-7 --ignore-daemonsets --delete-emptydir-data --timeout=300s
kubectl cordon node-7
# then upgrade, uncordon, and move to the next node
kubectl get pdb -A    # every workload with more than one replica has one""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "Every pod in two namespaces was evicted during a busy afternoon",
    "why": "One team deployed a batch job with no requests and no limits. It was BestEffort, so the kubelet evicted it first under memory pressure, but before that it had taken most of a node's memory and pushed the node into pressure, and the eviction order also took other BestEffort pods on that node. The quota existed but the batch job was in a namespace created the week before without one.",
    "fix": "A LimitRange and a ResourceQuota on every namespace, applied by the platform, not by teams, plus an admission policy that rejects any pod without a memory limit. The detection was the alert on node memory pressure, which fired after the evictions had started."},
   {"what": "A database maintenance window restarted every service in the cluster",
    "why": "Almost every service had a liveness probe that ran a query against the shared Postgres. During a thirty second failover, the probes failed, the kubelets restarted thousands of containers, and the restart storm plus the connection storm outlasted the maintenance by twenty minutes.",
    "fix": "Liveness reduced to a process check with no external calls, dependency checks moved to readiness, and a review rule that a liveness probe may not touch anything outside the pod."},
   {"what": "A config change reached production without a deploy and broke one service for six hours",
    "why": "Someone edited a ConfigMap that four services mounted as a volume. Two of them watched the file and picked up the change immediately, two did not, and the result was a partial rollout nobody could see in the deployment history because no deployment happened.",
    "fix": "Config is immutable per release: the ConfigMap name carries a hash, the pod template references it, and a config change produces a new ReplicaSet and a normal rollout. kubectl edit on a ConfigMap in production is blocked by RBAC for everyone but the platform team."},
  ],
  "question": "One team's change took down two other teams' services. Which of the three failures here would your cluster have prevented by default, and which needs a policy you have to write?",
 },
 {"title": "Two people and a managed cluster",
  "context": "A two person team runs a product on a managed cluster with three nodes and one namespace. No platform team, no service mesh, no Helm. They deploy with kubectl apply from a laptop, keep state in a managed database outside the cluster, and the cluster runs the API, a worker and a cron job. The setup is the right size, and the incidents are the ones a small team actually has: no guard rails, and a habit that works until it does not.",
  "flow": [
   {"step": "One namespace, one kubeconfig per environment, and the current context printed before every apply, because the most expensive mistake available is applying to the wrong cluster.",
    "code": r"""kubectl config current-context
# gke_project_zone_prod          <- read this before the next command
kubectl apply -f k8s/ -n app
kubectl rollout status deploy/api -n app""",
    "lang": "bash"},
   {"step": "Images are pinned by digest in the manifest that lives in the repo, and the digest is written by the release script rather than by hand.",
    "code": r"""DIGEST=$(docker buildx imagetools inspect registry.example.com/api:1.6.2 --format '{{.Manifest.Digest}}')
sed -i "s|image: registry.example.com/api:.*|image: registry.example.com/api@${DIGEST}|" k8s/api.yaml
git commit -am "release api 1.6.2" && kubectl apply -f k8s/api.yaml""",
    "lang": "bash"},
   {"step": "The stateful parts stay outside the cluster: a managed database and a managed object store, so the cluster can be rebuilt without a restore.",
    "code": r"""# in the cluster: stateless API, worker, cronjob
# outside: managed Postgres, object storage, and their own backups
kubectl get all -n app
# deployment.apps/api, deployment.apps/worker, cronjob.batch/nightly-report""",
    "lang": "bash"},
   {"step": "A nightly CronJob does the one thing the cluster owns: it writes a report to object storage and exits, with a history limit so old jobs do not pile up.",
    "code": r"""apiVersion: batch/v1
kind: CronJob
metadata: {name: nightly-report, namespace: app}
spec:
  schedule: "30 1 * * *"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec: {restartPolicy: OnFailure}""",
    "lang": "bash"},
   {"step": "Node upgrades and anything disruptive happen in a window, with a disruption budget so a single replica workload is not taken out silently.",
    "code": r"""kubectl get pdb -n app
# NAME  MIN AVAILABLE  ALLOWED DISRUPTIONS
# api   1              0                 <- single replica: upgrades must be planned

kubectl drain node-2 --ignore-daemonsets --delete-emptydir-data""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "A staging manifest was applied to production and deleted a Service",
    "why": "The kubeconfig had both contexts and the apply used whichever was current. The manifest had been edited for staging, including a renamed Service, and applying it to production replaced the object. Nothing in the pipeline checked the target.",
    "fix": "Separate kubeconfig files per environment, a wrapper script that prints the context and refuses unless it matches an expected string, and a namespace in every manifest so an apply cannot land in default."},
   {"what": "A rollback restored the broken version",
    "why": "Both releases used the same tag, latest. The rollback re-applied the previous manifest, which also said latest, so the cluster pulled the same new image again. The deployment history showed two revisions and no difference between them.",
    "fix": "Digests in the manifest, one tag per release, and a rollback that is a revert commit in git followed by an apply, so the deployed object and the repo agree."},
   {"what": "A node upgrade took the whole product down for eleven minutes",
    "why": "The API ran with one replica and no PodDisruptionBudget. Draining the node evicted the only pod, and the replacement took forty seconds to become ready on another node while the ingress had nothing to route to.",
    "fix": "Two replicas with a disruption budget of minAvailable 1, a readiness probe that gates traffic, and a rule that a drain is only run when kubectl get pdb shows an allowed disruption."},
  ],
  "question": "With two people and three nodes, what is the smallest set of guard rails you would insist on before the next release, and what would you deliberately leave out?",
 },
]

PROJECTS = [
 {"title": "A zero-downtime deploy you can prove",
  "brief": "A two replica service on a local kind cluster, with readiness, a preStop hook and a disruption budget, plus a load generator that runs through a rollout and counts failures. The number at the end is the point: zero non-200 responses.",
  "time": "A weekend",
  "stack": "kind or minikube, kubectl, a small API, hey or k6, Prometheus optional",
  "steps": [
   {"text": "Create the cluster and a namespace, and deploy two replicas with a readiness probe that only passes when the app can serve.",
    "code": r"""kind create cluster --name shipped
kubectl create namespace app
kubectl apply -f k8s/api.yaml -n app
kubectl get pods -n app -o wide"""},
   {"text": "Add the pieces that make a rollout safe: exec form, a SIGTERM handler that drains, and a preStop pause so the endpoint is removed first.",
    "code": r"""lifecycle: {preStop: {exec: {command: ["sleep", "5"]}}}
terminationGracePeriodSeconds: 40
# app: on SIGTERM, fail readiness, wait 3s, server.close(), exit 0"""},
   {"text": "Start the load generator and leave it running across the rollout.",
    "code": r"""hey -z 120s -c 30 -q 20 http://localhost:8080/health > load-before.txt &
# in another shell
kubectl set image deploy/api -n app api=registry.example.com/api:1.6.2
kubectl rollout status deploy/api -n app"""},
   {"text": "Read the failures, not the deploy status. A green rollout with failed requests is a failed test.",
    "code": r"""grep -E "Status code distribution" -A8 load-before.txt
# [200] 2391 responses
# no other codes: 0 failures"""},
   {"text": "Remove the preStop hook and repeat, so the fix has a control and you can describe the failure in an interview.",
    "code": r"""kubectl patch deploy/api -n app --type=json \
  -p '[{"op":"remove","path":"/spec/template/spec/containers/0/lifecycle"}]'
# rerun: 41 non-200 responses, all in the first 3 seconds of the rollout"""}],
  "done": ["A rollout under load produces zero non-200 responses, reproducibly.",
           "The pod's last state shows exit code 0 on stop, not 137.",
           "Removing the preStop hook reintroduces failures, and the numbers are recorded.",
           "A PodDisruptionBudget exists and allows zero voluntary disruptions only when capacity is short."],
  "learn": "That a rollout is a drain problem more than a scheduling problem, and that the only honest evidence is a request counter during the deploy."},
 {"title": "Break it five ways, then write the runbook",
  "brief": "A manifest set with five deliberate faults: a selector that matches nothing, a missing ConfigMap key, an unschedulable request, a wrong image tag, and a probe on the wrong port. Diagnose each with kubectl only, and write the symptom to command to cause path as a runbook.",
  "time": "Two evenings",
  "stack": "kind, kubectl, a text file for the runbook",
  "steps": [
   {"text": "Break the Service selector, then find it with endpoints rather than with logs.",
    "code": r"""kubectl get endpoints api -n app
# NAME  ENDPOINTS   AGE
# api   <none>      2m
kubectl get pods -n app --show-labels | head -3"""},
   {"text": "Remove a key the Deployment expects, and watch the pod state change rather than the app crash.",
    "code": r"""kubectl get pods -n app
# api-5c8b9f7d4-abcde   0/1   CreateContainerConfigError   0   40s
kubectl describe pod api-5c8b9f7d4-abcde -n app | tail -3"""},
   {"text": "Ask for more CPU than any node has, and read the scheduler's arithmetic.",
    "code": r"""kubectl get pods -n app
# api-6b8f7d9c4-2xk9p   0/1   Pending   0   30s
kubectl describe pod api-6b8f7d9c4-2xk9p -n app | tail -3
# 0/1 nodes are available: 1 Insufficient cpu."""},
   {"text": "Point at an image tag that does not exist, and separate a registry failure from an application failure.",
    "code": r"""kubectl get pods -n app
# api-7c9d8b6f5-fghij   0/1   ErrImagePull   0   20s
kubectl describe pod api-7c9d8b6f5-fghij -n app | grep -i "failed to pull\""""},
   {"text": "Put the readiness probe on a port nothing listens on, and see the pod stay Running and unready forever.",
    "code": r"""kubectl get pods -n app
# api-8d9c7b6a5-klmno   0/1   Running   0   3m
kubectl describe pod api-8d9c7b6a5-klmno -n app | grep -i "readiness probe failed\""""}],
  "done": ["Five faults, five distinct pod states, each diagnosed with one or two commands.",
           "The runbook maps symptom to command to cause, and a teammate can use it without you.",
           "You can say what each state ruled out, not only what it was.",
           "The fixed manifests deploy clean and every Service has endpoints."],
  "learn": "That Kubernetes failures are mostly state plus events, and that the pod state narrows the search before you read a single log line."},
 {"title": "A cluster that survives a reboot",
  "brief": "A single node cluster running a StatefulSet Postgres with a PersistentVolumeClaim, a CronJob backup to a host path, and a rehearsed restore. Then reboot the machine and prove the data is still there.",
  "time": "A weekend",
  "stack": "kind or k3s, a local path provisioner, Postgres 16, a backup script",
  "steps": [
   {"text": "Use a StatefulSet with a volumeClaimTemplate so the pod keeps its identity and its disk across restarts.",
    "code": r"""apiVersion: apps/v1
kind: StatefulSet
metadata: {name: pg, namespace: data}
spec:
  serviceName: pg
  replicas: 1
  template:
    spec:
      containers:
        - name: postgres
          image: postgres:16
          volumeMounts: [{name: data, mountPath: /var/lib/postgresql/data}]
  volumeClaimTemplates:
    - metadata: {name: data}
      spec: {accessModes: [ReadWriteOnce], resources: {requests: {storage: 5Gi}}}"""},
   {"text": "Give it a headless Service so the pod has a stable DNS name, which is what the StatefulSet contract is for.",
    "code": r"""apiVersion: v1
kind: Service
metadata: {name: pg, namespace: data}
spec:
  clusterIP: None
  selector: {app: pg}
  ports: [{port: 5432}]
kubectl exec -n data pg-0 -- getent hosts pg-0.pg.data.svc.cluster.local"""},
   {"text": "Write data, then reboot the machine, then check the row is still there and the pod came back with the same name.",
    "code": r"""kubectl exec -n data pg-0 -- psql -U postgres -c "create table t(id int); insert into t values (1);"
sudo reboot
kubectl get pods -n data
# pg-0   1/1   Running   0   90s
kubectl exec -n data pg-0 -- psql -U postgres -c "select count(*) from t;"
# 1"""},
   {"text": "Add the backup CronJob and run it by hand once, because a backup that has never run is a hope.",
    "code": r"""kubectl create cronjob pg-backup -n data --image=postgres:16 --schedule="0 2 * * *" \
  -- pg_dump -h pg-0.pg -U postgres -f /backup/pg.sql
kubectl create job --from=cronjob/pg-backup pg-backup-manual -n data
kubectl logs -n data job/pg-backup-manual"""},
   {"text": "Restore into a fresh pod and count the rows, which is the only proof the backup is usable.",
    "code": r"""kubectl exec -n data pg-0 -- psql -U postgres -c "drop table t;"
kubectl exec -n data pg-0 -- psql -U postgres -f /backup/pg.sql
kubectl exec -n data pg-0 -- psql -U postgres -c "select count(*) from t;"
# 1"""},
],
  "done": ["The data survives a full machine reboot and the pod keeps its name.",
           "The backup job runs on a schedule and its output is a real dump, not an empty file.",
           "A restore has been done once and the row count matches.",
           "You can explain why the StatefulSet, not the Deployment, and what a Deployment would have done to the data."],
  "learn": "That state in Kubernetes is a claim plus an identity plus a backup, and that a Deployment is the wrong object for anything that must not lose its disk."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "practical",
 "debugging", "debugging", "debugging", "system design", "system design",
 "practical", "practical", "practical", "practical", "practical",
 "practical", "practical", "system design", "system design", "practical",
 "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "A cluster is a desired state and a loop that chases it": {
  "svg": chain([
   {"t": "kubectl apply", "s": "your manifest, sent as a request, and then out of the picture", "f": "fails here: apply succeeded and the object is unchanged, because nothing in the file actually differed"},
   {"t": "API server", "s": "authenticates, runs admission webhooks, validates, and writes", "f": "fails here: a webhook rejects it, or a mutating webhook quietly changes your spec"},
   {"t": "etcd", "s": "stores the object as the desired state, versioned", "f": "fails here: the write is accepted but the cluster loses quorum and nothing reconciles"},
   {"t": "Controllers", "s": "compare desired to actual and create or delete objects", "f": "fails here: a Deployment creates a ReplicaSet that creates pods you never see in your manifest"},
   {"t": "Scheduler", "s": "picks a node that has the unallocated requests the pod asks for", "f": "fails here: Pending, because requests do not fit, or a node selector excludes every node"},
   {"t": "kubelet on the node", "s": "pulls the image, starts the containers, reports status back", "f": "fails here: ImagePullBackOff, CrashLoopBackOff, or Running and never ready"},
  ]),
  "caption": "One apply, six loops, and the failure each loop produces on its own.",
  "steps": steps(
   ("kubectl apply", "reads the file, computes a patch and sends the object to the API server, then stops", "a PATCH or POST with the object, and your identity", "an apply that changes nothing looks identical to one that worked, because the file and the live object already agreed"),
   ("API server", "authenticates the caller, runs admission webhooks, validates the schema, and writes the result", "the stored object, after any mutating webhook had its say", "a mutating webhook adds a sidecar or rewrites the image, so what runs is not what you wrote, and the diff is invisible in your repo"),
   ("etcd", "keeps the object as the single source of desired state, with a resource version", "a durable record every controller watches", "a lost quorum stops all writes while the running pods keep serving, so the cluster looks fine and cannot be changed"),
   ("Controllers", "watch for objects whose actual state differs from spec and create, update or delete children", "ReplicaSets, pods, endpoints, and status fields", "you see three pods and think you own them, but the Deployment owns a ReplicaSet that owns them, and deleting the ReplicaSet brings it back"),
   ("Scheduler", "filters nodes by requests, taints, affinity and volume topology, then binds the pod to one", "a binding, which the kubelet on that node sees", "a request larger than any node's free capacity means Pending forever, and the event says Insufficient cpu without saying which pod is hogging it"),
   ("kubelet on the node", "asks the runtime to pull and start the containers, runs the probes, and reports pod status", "container status, restart counts, and events", "a liveness probe failing turns into restarts with backoff, and the reason is in the last state and the previous container's logs, not in the current one"),
  ),
 },
 "Services, Endpoints, and how traffic finds a pod": {
  "svg": chain([
   {"t": "Client pod", "s": "calls a DNS name, never a pod IP", "f": "fails here: the name resolves to a Service in another namespace, or to nothing at all"},
   {"t": "CoreDNS", "s": "resolves api.namespace.svc.cluster.local to the ClusterIP", "f": "fails here: NXDOMAIN because the Service name or namespace is wrong"},
   {"t": "Service ClusterIP", "s": "a virtual IP that exists only in iptables or IPVS rules", "f": "fails here: a connection hangs because the rules point at endpoints that no longer exist"},
   {"t": "Endpoints list", "s": "the IPs of pods that match the selector and are ready", "f": "fails here: empty, because the selector matches nothing or every pod is unready"},
   {"t": "Pod IP and port", "s": "the targetPort on the container that actually listens", "f": "fails here: connection refused, because targetPort is not the port the process bound"},
   {"t": "Response", "s": "back through the same connection, rewritten in both directions", "f": "fails here: the client times out at its own deadline while the pod never logged the request"},
  ]),
  "caption": "The path a request takes to a pod, and the six places it stops.",
  "steps": steps(
   ("Client pod", "sends a request to a name, and expects the platform to find a backend", "a TCP connection to a Service DNS name and port", "the name is short and resolves in the client's own namespace, so a Service in another namespace is simply not found"),
   ("CoreDNS", "resolves the name to the Service's ClusterIP, or to pod IPs when the Service is headless", "an A record, with a short TTL cached by the client", "a Service created seconds ago can take a moment to appear in DNS, and a long-lived client can cache a stale answer"),
   ("Service ClusterIP", "is a virtual address with no interface behind it, implemented as rules on every node", "a rewritten destination, chosen per connection", "the rules are per node, so a node whose kube-proxy is unhealthy sends traffic nowhere while the Service object looks perfect"),
   ("Endpoints list", "is written by the endpoints controller from the selector plus pod readiness", "pod IPs and ports, kept current as pods come and go", "a selector with one wrong label produces an empty list, and the Service still resolves and still refuses every connection"),
   ("Pod IP and port", "receives the connection on the port the process bound", "the request, arriving on the container's real port", "a targetPort that does not match the listening port gives connection refused, which reads like a dead pod but is a one line mapping error"),
   ("Response", "returns through the same NAT rules, which are stateful for the life of the connection", "the response bytes to the client", "a pod deleted mid-connection leaves the client waiting until its own timeout, which is why graceful shutdown needs a drain before the process exits"),
  ),
 },
}}

VIDEOS = {
 "A cluster is a desired state and a loop that chases it": {
  "id": "klxZke9qbvg", "title": "Kubernetes Architecture Explained: Exploring etcd, Schedulers, Managers, and Node Components",
  "channel": "KodeKloud", "length": "9:08", "views": "19K",
  "why": "Nine minutes that walks the control plane and then a node, naming the component that does each job, which is the map you need before any debugging makes sense. Small at 19K views, and it is the clearest single pass over the loops.",
 },
 "Pods, not containers: what actually runs": {
  "id": "5cNrTU6o3Fw", "title": "Pods and Containers - Kubernetes Networking | Container Communication inside the Pod",
  "channel": "TechWorld with Nana", "length": "13:39", "views": "320K",
  "why": "It draws the pod's shared network namespace and then proves it, which is the fact that explains localhost between containers and the one-port-per-pod rule. 320K views because it is the part everyone gets wrong first.",
 },
 "Deployments, ReplicaSets, and a rollout you can roll back": {
  "id": "0QhUhrWGB9k", "title": "Kubernetes Deployment Strategies with Demos | Canary | Blue Green | Rolling Update",
  "channel": "Abhishek.Veeramalla", "length": "51:57", "views": "88K",
  "why": "Fifty minutes of live demos: a rolling update with maxSurge and maxUnavailable shown as pods appear, then canary and blue green for comparison. Long, and the only one here that shows the ReplicaSet pair during a rollout.",
 },
 "Services, Endpoints, and how traffic finds a pod": {
  "id": "T4Z7visMM4E", "title": "Kubernetes Services explained | ClusterIP vs NodePort vs LoadBalancer vs Headless Service",
  "channel": "TechWorld with Nana", "length": "24:13", "views": "703K",
  "why": "Every Service type demonstrated, including headless, with the endpoint list shown next to the pods, which is exactly the pair of commands this page tells you to run. The 703K views are earned.",
 },
 "Requests and limits: the numbers that decide eviction and OOM": {
  "id": "Q-mk6EZVX_Q", "title": "Day 16/40 - Kubernetes Requests and Limits - CKA Full Course 2025",
  "channel": "Tech Tutorials with Piyush", "length": "18:37", "views": "22K",
  "why": "Eighteen minutes on requests, limits, QoS classes and what happens when you exceed each, with the YAML written live. Small channel at 22K, and it covers the CPU throttling versus memory kill distinction that most videos skip.",
 },
 "ConfigMaps, Secrets, and configuration that survives a restart": {
  "id": "FAnQTgr04mU", "title": "Kubernetes ConfigMap and Secret as Kubernetes Volumes | Demo",
  "channel": "TechWorld with Nana", "length": "16:54", "views": "240K",
  "why": "It demonstrates the volume mount path specifically, including a live edit to the ConfigMap and the file changing in the pod, which is the behaviour that differs from environment variables. Six years old and still the clearest demo of that difference.",
 },
 "Probes: readiness, liveness, and the restart loops they cause": {
  "id": "fqfieWP1jY4", "title": "Kubernetes Health Checks: Liveness vs. Readiness vs. Startup Probe",
  "channel": "Anton Putra", "length": "2:35", "views": "26K",
  "why": "Two and a half minutes, three probes, and a demo of what each failure does to a pod. Short by design, and the only one here that shows the startup probe holding liveness off while an app warms up.",
 },
 "Debugging a pod that will not start": {
  "id": "aEPIlQBWBGQ", "title": "Day-2 | Kubernetes Troubleshooting | CrashLoopBackOff with 3 real time scenarios including OOMKilled",
  "channel": "Abhishek.Veeramalla", "length": "42:03", "views": "75K",
  "why": "Three broken deployments debugged live, with kubectl describe and kubectl logs --previous used in the order that actually works. Forty two minutes of exactly the workflow this page describes, including the OOMKilled case.",
 },
}
