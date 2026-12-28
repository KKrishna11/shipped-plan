# -*- coding: utf-8 -*-
"""Deep page: Docker."""

from diagrams import chain, steps

PAGE = {
 "title": "Docker",
 "standfirst": "Docker is three things wearing one name: a packaging format for a filesystem, a way to run a process with its own view of the machine, and a toolchain for building and shipping both. Most people learn the commands and then spend two years being surprised by image sizes, exit codes and lost data. This page is the part after the commands.",
 "what": {
  "plain": "A Docker image is a stack of read-only filesystem layers plus a small config: the command to run, the working directory, the environment, the ports to expose. A container is one process started from that image, with a private view of the process table, the network and the filesystem, plus limits on what it can use. There is no virtual machine in the middle. The kernel on the host runs your process directly, and namespaces decide what it can see while cgroups decide how much it can use. Docker the tool builds images, stores them in a registry and starts containers from them. Everything else in the ecosystem, including Kubernetes, speaks the same image format.",
  "picture": "An API runs as three containers behind a load balancer, built by a CI job that pushes to a registry on every merge. One Tuesday the image grows from 240MB to 1.4GB because a build stage stopped being multi-stage and the toolchain came along for the ride. Pulls go from 4 seconds to 50 on every new node, the autoscaler starts timing out, and the deploy that looked green takes nine minutes to roll out. Nothing in the application code changed. The regression was a Dockerfile edit nobody reviewed.",
  "aside": "Docker is easy to start and hard to be careful with, because almost every mistake still runs. A 1.4GB image works. Root inside the container works. Data in the writable layer works until the container is replaced. The feedback arrives weeks later, on someone else's machine.",
 },
 "why": {
  "problem": "Your application has to run on a laptop, in CI, on a staging box and in production, and those four places have different operating systems, different installed libraries and different versions of everything. Before containers, the difference was absorbed by a runbook and a person who knew the incantations. The container is that runbook, written down and executed identically everywhere.",
  "before": "Before containers, a deploy was a tarball plus a wiki page: install these packages, create this user, copy the config to this path, restart the service. Virtual machines made the unit bigger, not simpler, and a VM per service was too expensive to do properly. Docker took two Linux features that had existed for years, namespaces and cgroups, and put an image format and a registry in front of them, which is the part that made it spread.",
  "aside": "The trade is real. You get one artifact that runs anywhere with the same kernel family, and you take on a new layer of things that can be wrong: a base image with a vulnerability, a layer that caches too much, a process that does not hear SIGTERM, and a filesystem that quietly disappears when the container is replaced.",
 },
 "concepts": [
  {"name": "Images are layers, containers are processes",
   "body": "An image is a JSON config plus a list of filesystem layers, each one a tar of the changes the previous instruction made. Layers are content addressed and shared, so ten images built on the same base store that base once on disk and pull it once over the network. A container is not a small machine: it is one process, started by the runtime, with a new set of namespaces. The PID namespace makes it PID 1 in its own table, the mount namespace gives it the image's filesystem plus a thin writable layer on top, the network namespace gives it its own interfaces and loopback, and a cgroup caps its CPU, memory and process count. Because the writable layer belongs to the container, anything written outside a volume is gone when the container is removed. And because there is no guest kernel, the host kernel version is your kernel version, which is why a container built for a newer kernel can fail on an older host and why a kernel vulnerability is a host problem, not a container problem.",
   "code": r"""docker pull nginx:1.27-alpine
# 1.27-alpine: Pulling from library/nginx
# 8a1a5c8b0f2f: Pull complete      <- one line per layer, shared with other images

# the config inside the image: how many layers, and what it runs
docker image inspect nginx:1.27-alpine \
  --format '{{len .RootFS.Layers}} layers, entrypoint={{.Config.Entrypoint}}, cmd={{.Config.Cmd}}'

docker run -d --name web -p 8080:80 nginx:1.27-alpine

# the host sees a normal process, with a host pid
docker top web
# UID  PID    PPID   CMD
# root 40211  40188  nginx: master process nginx -g daemon off;

# inside the container the same process is PID 1, and the host is not visible
docker exec web ps -eo pid,ppid,cmd
# PID  PPID  CMD
#   1     0  nginx: master process nginx -g daemon off;

docker inspect web --format 'pid={{.State.Pid}} mem={{.HostConfig.Memory}} cpus={{.HostConfig.NanoCpus}}'

# what is actually enforced on this host
cat /sys/fs/cgroup/system.slice/docker-$(docker inspect -f '{{.Id}}' web).scope/memory.max""",
   "lang": "bash"},
  {"name": "The Dockerfile, and why layer order decides build time",
   "body": "Every Dockerfile instruction that changes the filesystem creates a layer, and the builder caches each layer keyed on the instruction plus, for COPY and ADD, a checksum of the files it copies. A cache hit reuses the layer and skips the work. A cache miss invalidates that layer and every layer after it, which is why order is the whole game. Copy your source before installing dependencies and every one line change reinstalls everything; copy the manifest first and only the last two layers rebuild. RUN is keyed on the command string alone, so a RUN that installs from the network can silently serve a cached layer built months ago, and --no-cache is the honest way to find out. The build context is the directory you pass to docker build, and it is sent to the builder in full unless a .dockerignore excludes it, so a node_modules folder or a .git directory makes every build slower for files the image never uses. BuildKit adds cache mounts, which keep a package manager cache across builds without baking it into a layer.",
   "code": r"""# slow: any source change reinstalls every dependency
COPY . .
RUN npm ci

# fast: dependencies are a layer of their own, invalidated only by the lockfile
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev
COPY src ./src

# .dockerignore is part of the build, not a nicety
# node_modules
# .git
# dist
# *.log

docker build -t api:dev .
# => CACHED [2/6] COPY package.json package-lock.json ./
# => CACHED [3/6] RUN npm ci --omit=dev
# => [4/6] COPY src ./src          <- only this and below re-run

# what the context actually was, and where the bytes went
docker build --progress=plain -t api:dev . 2>&1 | grep -E "transferring context|CACHED"
# transferring context: 412.6MB 1.9s done       <- node_modules was not ignored
docker history --no-trunc --format '{{.Size}}\t{{.CreatedBy}}' api:dev | head -6""",
   "lang": "bash"},
  {"name": "Multi-stage builds and images small enough to ship",
   "body": "A build needs a compiler, a package manager and source code. A running service needs none of them. A multi-stage build uses several FROM blocks in one Dockerfile and copies only the finished artifact from the earlier stage into the last one, so the toolchain stays in an intermediate image that is never shipped. That is the single biggest lever on image size, and size is not vanity: every node pulls the image, so 1.2GB instead of 160MB is 50 seconds instead of 6 on a cold node, and it is that much more surface to scan for vulnerabilities. Past multi-stage, the levers are a smaller runtime base (alpine uses musl, which breaks some native modules; distroless has no shell at all), not installing recommended packages, and cleaning up in the same RUN that created the mess, because a delete in a later layer does not remove bytes from the earlier one. Pin the base by digest rather than tag if you want the same build next month, run as a non-root user, and keep the artifact architecture honest: an image built on an ARM laptop runs on an ARM host, and multi-arch builds are how you ship one tag that works on both.",
   "code": r"""FROM node:22-bookworm AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build && npm prune --omit=dev

FROM gcr.io/distroless/nodejs22-debian12 AS runtime
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
USER nonroot
EXPOSE 8080
CMD ["dist/server.js"]

docker build -t api:1.4.0 .
docker images api:1.4.0
# REPOSITORY  TAG    IMAGE ID       CREATED         SIZE
# api         1.4.0  c1f0a2b7d9e4   4 seconds ago   168MB

# the same source with a single stage, for comparison
# api  single-stage  7a41...   2 minutes ago   1.24GB

# what is in it, and what it would cost you
docker scout cves api:1.4.0 --only-severity critical,high
docker run --rm --entrypoint /nodejs/node api:1.4.0 -e "console.log(process.getuid())"
# 65532   <- nonroot, not 0

# one tag, two architectures
docker buildx build --platform linux/amd64,linux/arm64 -t registry.example.com/api:1.4.0 --push .""",
   "lang": "bash"},
  {"name": "Volumes, bind mounts, and where state actually lives",
   "body": "A container's writable layer is disposable by design: remove the container and the layer goes with it. Anything that must outlive a container lives in a mount. There are two kinds and they behave differently. A named volume is managed by Docker, created on first use, stored under /var/lib/docker/volumes on the host, and it survives docker rm and docker compose down; it is the right choice for a database. A bind mount maps a host path into the container, which is what you want for local development and config files, because the editor and the container see the same bytes; it is also how you accidentally let a container write to your home directory as root. A tmpfs mount is memory only and disappears with the container. Two details cause most of the pain. First, a named volume is populated from the image the first time it is created, and never again, so a config baked into the image will not appear in a volume that already exists. Second, ownership is by numeric uid: a container running as uid 1000 writing to a volume owned by root gets a permission error that looks like an application bug. Backups are your job, and the honest way is a throwaway container that tars the volume to a host path.",
   "code": r"""docker volume create pgdata
docker run -d --name pg \
  -e POSTGRES_PASSWORD=dev \
  -v pgdata:/var/lib/postgresql/data \
  postgres:16

docker volume inspect pgdata --format '{{.Mountpoint}} {{.Driver}}'
# /var/lib/docker/volumes/pgdata/_data local

# where the bytes are on the host, and who owns them
docker exec pg ls -ld /var/lib/postgresql/data
# drwx------ 19 postgres postgres 4096 ...

# back it up without stopping the service: a second container, same volume
docker run --rm -v pgdata:/data -v "$PWD":/backup alpine \
  tar czf /backup/pg-$(date +%F).tgz -C /data .

docker rm -f pg            # volume survives
docker volume ls -f name=pgdata
docker compose down -v     # this is the one that deletes it

# bind mount for development: same files on both sides
docker run --rm -v "$PWD/src":/app/src:ro -p 3000:3000 api:dev""",
   "lang": "bash"},
  {"name": "Bridge networks, published ports, and service names",
   "body": "Every container gets its own network namespace, so localhost inside a container means that container only. Containers reach each other over a network, and the default bridge is the one that causes trouble: it has no embedded DNS, so you get an IP address that changes on restart and nothing resolves by name. A user-defined bridge network gives you DNS by container name and by network alias, which is why db works as a hostname inside a compose stack and not with plain docker run on the default bridge. Publishing a port is separate from reaching a container: -p 8080:80 asks the host to forward 8080 to port 80 in the container, implemented with NAT rules, and by default it binds every interface, so the service is reachable from the network even if you meant it for yourself. Use -p 127.0.0.1:8080:80 when that matters. Inside the network, containers talk on the container port and never on the published one, so an app that calls itself on the published port is talking to the host, not to its neighbour. Two containers in one network reach each other even if neither publishes anything, which is the usual reason a port mapping is unnecessary in production.",
   "code": r"""docker network create app
docker run -d --name db --network app -e POSTGRES_PASSWORD=dev postgres:16
docker run -d --name api --network app -p 127.0.0.1:3000:3000 api:1.4.0

# name resolution inside the network
docker exec api getent hosts db
# 172.18.0.2      db

docker network inspect app \
  --format '{{range .Containers}}{{.Name}} {{.IPv4Address}}{{"\n"}}{{end}}'
# api 172.18.0.3/16
# db 172.18.0.2/16

# from the host, the published port only, and only on loopback
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000/health   # 200

# the two errors that mean different things
# dial tcp 127.0.0.1:5432: connect: connection refused   <- localhost is the api container
# Error: Bind for 0.0.0.0:3000 failed: port is already allocated  <- host port taken""",
   "lang": "bash"},
  {"name": "Compose as the contract for a local stack",
   "body": "A compose file is a declarative description of a set of containers, their network, their volumes and their startup order, and its real value is that it is a file a new teammate can run. One command brings the stack up, one command takes it down, and the environment variables, ports and volumes are written down instead of living in someone's shell history. The trap is depends_on. By default it waits for the dependency's container to start, not for the process inside it to be ready, so an API that connects to Postgres on boot loses the race roughly every time. The fix is a healthcheck on the dependency plus condition: service_healthy, which makes the dependency a real precondition. Named volumes and networks are created per project, and the project name defaults to the directory, so two checkouts of the same repo do not collide. Compose is a local and single-host tool; it is not a scheduler, it has no self healing across machines, and the moment you need rolling deploys across nodes you are moving to something else, but the file stays useful for development.",
   "code": r"""services:
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: dev
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 10
  api:
    build: .
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      DATABASE_URL: postgres://postgres:dev@db:5432/app
    depends_on:
      db:
        condition: service_healthy
volumes:
  pgdata:

docker compose up -d --build
docker compose ps            # db healthy, api running
docker compose logs -f api
docker compose down          # keeps the volume
docker compose down -v       # deletes it, and the data

# the failure without the healthcheck
# api  | Error: connect ECONNREFUSED 172.18.0.2:5432
# api exited with code 1, then restarted four times until Postgres was ready""",
   "lang": "bash"},
  {"name": "Debugging a container that misbehaves",
   "body": "A container that will not start is a process that will not start, so the first question is always the same: what did it print, and what code did it exit with. The exit code tells you which world you are in. 0 means it finished, which for a server means it should not have. 1 is the application's own error, and the logs have it. 137 is 128 plus 9, a SIGKILL: the kernel out-of-memory killer, docker stop running out of grace, or an orchestrator killing it, and docker inspect tells you which by showing OOMKilled and the restart count. 143 is SIGTERM received and honoured. 126 and 127 mean the entrypoint is not executable or not found, which is usually a shell-form CMD or a missing binary in a slim base. The order that works: docker ps -a for the code, docker inspect for the state, docker logs for what it said, docker stats for what it used, and then a shell in the same image to reproduce by hand. That last step needs a shell, so a distroless image gets a debug container instead, which is also the reminder that no shell in production is a feature.",
   "code": r"""docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
# NAMES  STATUS                      IMAGE
# api    Exited (137) 2 minutes ago  api:1.4.0
# db     Up 6 minutes (healthy)      postgres:16

docker inspect api --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
# exit=137 oom=true restarts=6

docker logs --since 10m --tail 80 api
docker stats --no-stream
# NAME  CPU %  MEM USAGE / LIMIT     MEM %
# api   0.31%  489.2MiB / 512MiB     95.5%

# reproduce by hand in the same image, with the same env, and a shell
docker run --rm -it --entrypoint sh \
  -e DATABASE_URL=postgres://postgres:dev@db:5432/app api:1.4.0
# /app # node dist/server.js
# FATAL ERROR: Reached heap limit Allocation failed - JavaScript heap out of memory

# no shell in the image (distroless, scratch): attach a debug container instead
docker debug api          # Docker Desktop
kubectl debug -it pod/api --image=busybox --target=api""",
   "lang": "bash"},
  {"name": "Signals, PID 1, and graceful shutdown",
   "body": "When you run docker stop, the runtime sends SIGTERM to PID 1 inside the container, waits ten seconds, then sends SIGKILL. Two things go wrong at that point. First, PID 1 in a Linux namespace has special rules: signals sent to a process that has no handler are ignored by default for the init process, so an application that does not install a SIGTERM handler simply never learns it was asked to stop, and gets killed at the ten second mark with exit code 137. Second, the shell form of CMD and ENTRYPOINT runs your command under /bin/sh -c, so PID 1 is the shell, the shell does not forward SIGTERM to its child, and the same ten second wait ends the same way. The exec form makes your process PID 1, and a SIGTERM handler makes it exit cleanly: stop accepting, finish in-flight requests, close the pool, exit 0. Zombie processes are the other half of PID 1 duty, which is why --init or tini exists: it reaps orphans and forwards signals. In production the shutdown budget is a number you choose in three places at once, the app's drain timeout, the stop grace period and the orchestrator's termination grace period, and they only work if the load balancer stops sending traffic before the signal arrives.",
   "code": r"""# shell form: PID 1 is sh, node never sees SIGTERM, docker waits 10s then kills
CMD node dist/server.js

# exec form: node is PID 1 and receives SIGTERM
CMD ["node", "dist/server.js"]

# a handler that actually drains
process.on("SIGTERM", async () => {
  server.close();                       // stop accepting new connections
  await pool.end();                     // let queries finish
  process.exit(0);                      // 0, not 137
});

docker stop -t 30 api
docker events --filter container=api --format '{{.Time}} {{.Action}}'
# 1735300000 kill
# 1735300000 die          <- exitCode=0 when the handler worked

# what the container actually got, when it did not
docker inspect api --format '{{.State.ExitCode}} {{.State.OOMKilled}}'
# 137 false        <- SIGKILL after the grace period, not the OOM killer

# and the flags that make the timing explicit
docker run --init --stop-timeout 30 api:1.4.0
# Dockerfile: STOPSIGNAL SIGTERM
# compose:    stop_grace_period: 30s""",
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The 1.2GB image that took eleven minutes to build",
   "problem": "A Node API image is 1.24GB and a cold build in CI takes 11 minutes. The application is 4,000 lines. Every merge re-downloads the same packages, every node pulls the whole image, and the deploy step is the slowest part of the pipeline.",
   "steps": [
    {"text": "Measure before changing anything. Layer sizes, in order, tell you which instruction is responsible.",
     "code": r"""docker images api:dev
# REPOSITORY  TAG  IMAGE ID       SIZE
# api         dev  7a41c9f2e0b3   1.24GB

docker history --format '{{.Size}}\t{{.CreatedBy}}' api:dev | head -8
# 612MB   /bin/sh -c #(nop) COPY dir:9f2c... in /app     <- node_modules from the host
# 298MB   /bin/sh -c npm install
# 141MB   /bin/sh -c apt-get update && apt-get install -y build-essential
# 96MB    /bin/sh -c #(nop) COPY dir:41a2... in /app/src
# 78MB    /bin/sh -c #(nop)  CMD [\"node\" \"dist/server.js\"]
# 71MB    /bin/sh -c #(nop) WORKDIR /app""",
     "lang": "bash"},
    {"text": "Look at the build context. If the number is in the hundreds of megabytes, the builder is uploading files the image never uses.",
     "code": r"""docker build --progress=plain -t api:dev . 2>&1 | grep -E "transferring context|CACHED|DONE"
# transferring context: 412.6MB 1.9s done
# => [2/5] COPY . .                    <- 412MB of context, including node_modules
# => [3/5] RUN npm install             <- 3m 42s, on top of the copied modules""",
     "lang": "bash"},
    {"text": "Write the .dockerignore first. It is one file, it costs nothing, and it removes most of the context and the accidental secrets.",
     "code": r"""# .dockerignore
node_modules
.git
dist
coverage
*.log
.env
.env.*
Dockerfile
docker-compose*.yml

# same command again
docker build --progress=plain -t api:dev . 2>&1 | grep "transferring context"
# transferring context: 2.1MB 0.1s done""",
     "lang": "bash"},
    {"text": "Reorder the Dockerfile so dependencies are a layer of their own, and use a cache mount so the package manager keeps its downloads without baking them in.",
     "code": r"""FROM node:22-bookworm AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build && npm prune --omit=dev

# a one line source change now rebuilds two layers, not five
# => CACHED [3/6] RUN npm ci        0.4s
# => [4/6] COPY . .                 0.3s
# => [5/6] RUN npm run build        14.2s""",
     "lang": "bash"},
    {"text": "Add the second stage so the compiler, the dev dependencies and the apt packages stay in the builder, and run as a non-root user in the image you ship.",
     "code": r"""FROM gcr.io/distroless/nodejs22-debian12 AS runtime
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
USER nonroot
EXPOSE 8080
CMD ["dist/server.js"]

docker build -t api:1.4.0 .
docker images api:1.4.0 --format '{{.Size}}'      # 168MB, from 1.24GB""",
     "lang": "bash"},
    {"text": "Prove the numbers that matter: cold build time, image size, pull time on a node, and what is left to scan.",
     "code": r"""# before: 11m 20s cold, 1.24GB, 48s pull on a new node, 412 CVEs to triage
# after:  1m 05s cold, 168MB, 6s pull, 21 CVEs, 0 critical

docker scout cves api:1.4.0 --only-severity critical,high
docker run --rm --entrypoint /nodejs/node api:1.4.0 -e "console.log(process.getuid())"
# 65532""",
     "lang": "bash"}],
   "final": "A build that reuses its expensive layers, an image small enough to pull on every node, and a runtime that does not need a compiler or a root account."},
  {"title": "Works on my laptop, exits 1 in CI",
   "problem": "A service connects to Postgres, runs fine under docker compose locally, and fails in CI with a single line in the logs: connect ECONNREFUSED 127.0.0.1:5432. The same compose file, the same image, a fresh machine.",
   "steps": [
    {"text": "Read the exit code and the log together. Code 1 is the application speaking, so the log has the answer.",
     "code": r"""docker compose ps
# NAME  SERVICE  STATUS
# api   api      Exited (1)
# db    db       Up 4 seconds

docker compose logs api | tail -5
# api  | Error: connect ECONNREFUSED 127.0.0.1:5432
# api  |     at TCPConnectWrap.afterConnect""",
     "lang": "bash"},
    {"text": "Name the mistake: 127.0.0.1 inside a container is that container, not the host and not the database container.",
     "code": r"""docker exec api sh -c 'getent hosts 127.0.0.1; ip route | head -2'
# 127.0.0.1  localhost
# default via 172.18.0.1 dev eth0

# so the URL was pointing at the api container's own loopback
# DATABASE_URL=postgres://postgres:dev@127.0.0.1:5432/app""",
     "lang": "bash"},
    {"text": "Point it at the service name on the shared network, and check resolution before blaming the app.",
     "code": r"""# DATABASE_URL=postgres://postgres:dev@db:5432/app
docker exec api getent hosts db
# 172.18.0.2      db

docker exec api sh -c 'nc -z db 5432 && echo open || echo closed'
# open""",
     "lang": "bash"},
    {"text": "Fix the second failure hiding behind the first: depends_on waits for the container to start, not for Postgres to accept connections.",
     "code": r"""# the race, made visible
docker compose up -d --force-recreate api
# api  | Error: connect ECONNREFUSED 172.18.0.2:5432   <- now the right address
# api  |     at TCPConnectWrap.afterConnect
# api exited with code 1""",
     "lang": "bash"},
    {"text": "Make readiness a precondition with a healthcheck and a condition, then verify from a clean slate: no volumes, no containers, nothing cached.",
     "code": r"""services:
  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 10
  api:
    depends_on:
      db:
        condition: service_healthy

docker compose down -v
docker compose up -d --wait
docker compose ps
# db   healthy
# api  running""",
     "lang": "bash"},
    {"text": "Keep the check in CI so the next cold start is tested rather than hoped for, and make the app tolerate a late database instead of crashing on boot.",
     "code": r"""# CI step: a cold start, timed
docker compose down -v && time docker compose up -d --wait
# real 0m18.4s, exit 0

# and a retry loop in the app, so a restart of the database is not an outage
for (let i = 0; i < 30; i++) {
  try { await pool.query("select 1"); break; }
  catch { await new Promise(r => setTimeout(r, 1000)); }
}""",
     "lang": "bash"}],
   "final": "A hostname that resolves, a startup order that waits for readiness rather than start, and a CI step that would fail if either regressed."},
  {"title": "The deploy that drops requests for ten seconds",
   "problem": "Every deploy produces about ten seconds of 502s from the load balancer, then recovers. The service has a graceful shutdown handler that was written and reviewed. It has never run.",
   "steps": [
    {"text": "Confirm the shape from the load balancer's side, so the timing is a number and not a feeling.",
     "code": r"""# access log during a deploy, grouped by second
# 12:04:01  200  1841
# 12:04:02  502   143
# 12:04:03  502   151
# ... ten seconds of 502s, then clean again

# and from the container side
docker ps -a --format '{{.Names}}\t{{.Status}}'
# api-7d9f  Exited (137) 12 seconds ago""",
     "lang": "bash"},
    {"text": "Read the exit code before reading the code. 137 with OOMKilled false means SIGKILL, which means the process was still running when the grace period expired.",
     "code": r"""docker inspect api-7d9f --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
# exit=137 oom=false

docker events --since 15m --filter container=api-7d9f --format '{{.Time}} {{.Action}}'
# 1735300000 kill
# 1735300010 die      <- exactly ten seconds later, the default grace period""",
     "lang": "bash"},
    {"text": "Find why the handler never ran. The shell form of CMD puts /bin/sh at PID 1, and the shell does not forward SIGTERM to its child.",
     "code": r"""docker inspect api:1.4.0 --format '{{.Config.Cmd}}'
# [/bin/sh -c node dist/server.js]

docker exec api-7d9f ps -eo pid,ppid,cmd | head -3
# PID  PPID  CMD
#   1     0  /bin/sh -c node dist/server.js
#  17     1  node dist/server.js      <- the signal never arrives here""",
     "lang": "bash"},
    {"text": "Switch to the exec form so the application is PID 1, and make the handler drain instead of just logging.",
     "code": r"""# Dockerfile
CMD ["node", "dist/server.js"]

// server.js
let draining = false;
process.on("SIGTERM", async () => {
  draining = true;
  health.setState("draining");        // readiness fails, the balancer stops routing
  await new Promise(r => setTimeout(r, 3000));   // let the balancer notice
  server.close();
  await pool.end();
  process.exit(0);
});""",
     "lang": "bash"},
    {"text": "Give the shutdown a budget that fits inside the platform's, and make the platform wait for the drain before it removes the container.",
     "code": r"""# Dockerfile: what docker stop sends, and how long it waits
STOPSIGNAL SIGTERM

# compose
stop_grace_period: 30s

# kubernetes: the same budget in three places, and a preStop pause so the
# endpoint is removed from the balancer before the signal arrives
terminationGracePeriodSeconds: 40
lifecycle: {preStop: {exec: {command: ["sleep", "5"]}}}

# the app's own drain: 3s wait + up to 20s for in-flight requests, then exit""",
     "lang": "bash"},
    {"text": "Prove it under load, during a real rolling restart, with a request counter rather than a log grep.",
     "code": r"""# before: 100 req/s, 2 replicas, rolling restart -> 1,412 non-200 responses
# after:  100 req/s, 2 replicas, rolling restart -> 0 non-200, p99 210ms

for i in $(seq 1 2000); do curl -s -o /dev/null -w '%{http_code}\n' localhost:8080/health; done \
  | sort | uniq -c
# 2000 200""",
     "lang": "bash"}],
   "final": "A signal that reaches the process, a drain that finishes inside the grace period, and a rolling restart with no failed requests."},
  {"title": "Disk full at 3am, from logs written inside the container",
   "problem": "The host running eight containers fills its disk overnight. Postgres refuses writes, the API starts returning 500, and the alert that fired was about disk space, three hours after the cause.",
   "steps": [
    {"text": "Find who is using the space, at the level Docker manages, before touching anything.",
     "code": r"""df -h /var/lib/docker
# /dev/sda1  100G  98G  2.0G  98% /

docker system df
# TYPE            TOTAL  ACTIVE  SIZE     RECLAIMABLE
# Images          34     8       18.2GB   9.4GB (51%)
# Containers      12     8       41.6GB   0B
# Local Volumes   9      3       22.1GB   1.2GB
# Build Cache     141    0       6.8GB    6.8GB""",
     "lang": "bash"},
    {"text": "Containers at 41GB is the anomaly. The writable layer column names the container.",
     "code": r"""docker ps -s --format 'table {{.Names}}\t{{.Size}}'
# NAMES  SIZE
# api   38.4GB (virtual 38.6GB)      <- the writable layer, not the image
# db    1.1GB (virtual 1.1GB)
# web   412MB (virtual 412MB)""",
     "lang": "bash"},
    {"text": "Look inside the writable layer. A file path that is not a mount is inside it.",
     "code": r"""docker exec api du -sh /var/log/app/* 2>/dev/null | sort -h | tail -3
# 38G     /var/log/app/api.log

docker inspect api --format '{{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}}{{"\n"}}{{end}}'
# (nothing)      <- /var/log was never a volume, so it lives in the layer""",
     "lang": "bash"},
    {"text": "Name the cause. The application logs to a file, the file has no rotation, and the file is in the layer Docker keeps for the container's lifetime.",
     "code": r"""// the line responsible
fs.createWriteStream("/var/log/app/api.log", { flags: "a" });
// and nothing in the image rotates it: no logrotate, no max size

# and the daemon's own log driver is unbounded too, on the default config
docker info --format '{{.LoggingDriver}}'
# json-file""",
     "lang": "bash"},
    {"text": "Fix it in two places: log to stdout so the platform owns the file, and cap the driver so the platform's file cannot grow without limit.",
     "code": r"""// stdout, one line of JSON, no file path
console.log(JSON.stringify({ ts: new Date().toISOString(), level, msg, ...fields }));

# /etc/docker/daemon.json
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "50m", "max-file": "5" }
}
# 50MB x 5 per container, and the oldest file is deleted, so 250MB is the ceiling""",
     "lang": "bash"},
    {"text": "Reclaim the space that is already gone, and add the alert that fires on the cause rather than the symptom.",
     "code": r"""docker system prune -f --filter until=168h     # dangling images and stopped containers
docker builder prune -f --filter until=168h
docker system df
# Containers 8 active 3.2GB, reclaimable 0B

# alert on: container writable layer > 2GB, and on /var/lib/docker > 80%
# both are available before the disk is full""",
     "lang": "bash"}],
   "final": "Logs that leave the container through stdout, a driver with a hard ceiling, and an alert on the layer size instead of on the disk being full."},
 ],
 "mistakes": [
  {"title": "Shipping :latest, and a base image that changes under you",
   "wrong": r"""FROM node:22
# and in the pipeline
kubectl set image deploy/api api=registry.example.com/api:latest""",
   "right": r"""FROM node:22-bookworm@sha256:3f1c8f0a9b7e...
docker build -t registry.example.com/api:1.4.0 -t registry.example.com/api:sha-$(git rev-parse --short HEAD) .
docker push registry.example.com/api:sha-$(git rev-parse --short HEAD)""",
   "why": "A tag is a pointer someone can move. node:22 today and node:22 in three weeks are different filesystems, so the same commit builds two different images and the difference never appears in a diff. :latest in a deployment means the pod that restarts at 4am can come up on a different image than the one that was tested, which turns a restart into an unreviewed deploy. You find it as a bug that cannot be reproduced from the commit, or as a node pool that runs two versions at once after a scale-up. Pin the base by digest, tag every build with the commit sha and a version, deploy the sha, and let the version tag be the human label."},
  {"title": "Running the application as root inside the container",
   "wrong": r"""FROM node:22-bookworm
WORKDIR /app
COPY . .
CMD ["node", "dist/server.js"]
# uid 0, and the writable layer is root owned""",
   "right": r"""FROM node:22-bookworm
WORKDIR /app
COPY --chown=10001:10001 . .
USER 10001
# and at run time
# --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges""",
   "why": "Root in a container is root on the host for anything the kernel checks by uid: a bind mounted socket, a hostPath volume, a kernel bug that escapes the namespace. It also means every file the app writes in a volume is owned by root, which is how the next container running as a normal user gets a permission denied on its own data. You find it late, in a security review or in a volume that only one image can read. Add USER to the Dockerfile, chown the files at COPY time, drop capabilities, and make the filesystem read-only with an explicit tmpfs for the paths that need writes."},
  {"title": "Keeping state in the container's writable layer",
   "wrong": r"""docker run -d --name pg -e POSTGRES_PASSWORD=dev postgres:16
# no volume: the data directory is in the writable layer

docker rm -f pg && docker run -d --name pg ...
# and the database is empty""",
   "right": r"""docker run -d --name pg -e POSTGRES_PASSWORD=dev \\
  -v pgdata:/var/lib/postgresql/data postgres:16

docker compose down       # volume survives
docker compose down -v    # only this deletes it, on purpose""",
   "why": "The writable layer belongs to one container and is deleted with it, so a recreate, an image update or a compose down takes the data with it. It also grows without limit and cannot be backed up or moved independently of the container. You find it as an empty database after a deploy, or as a 40GB container that no volume tools can see. Mount a named volume for anything that must outlive the container, back it up with a throwaway container that tars it to a host path, and check the mount list in docker inspect before you trust a stack with data."},
  {"title": "COPY . . with no .dockerignore",
   "wrong": r"""COPY . .
RUN npm ci
# context: 412MB, and .env, .git and node_modules are now in the image""",
   "right": r"""# .dockerignore: node_modules, .git, dist, *.log, .env*
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY src ./src""",
   "why": "Everything in the context is sent to the builder and anything copied lands in a layer, so a stray .env is a credential inside an image that gets pushed to a registry, and node_modules from the host replaces the ones the image installed, with the wrong architecture and the wrong versions. It also busts the cache on every unrelated file change, which is where the eleven minute builds come from. You find it with docker history, or by listing the image contents and finding a file you never meant to ship. Add the .dockerignore before the first build, copy the manifest before the source, and treat an image as public the moment it is pushed."},
  {"title": "Baking secrets in with ENV or ARG",
   "wrong": r"""ARG NPM_TOKEN
RUN npm config set //registry.npmjs.org/:_authToken $NPM_TOKEN
ENV DATABASE_URL=postgres://user:hunter2@db:5432/app""",
   "right": r"""RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
# and at run time, from the platform's secret store
docker run -e DATABASE_URL="$(cat /run/secrets/db_url)" api:1.4.0""",
   "why": "ENV and ARG values are recorded in the image config and in the history of the layer that used them, so anyone who can pull the image can read them, and rotating the secret does not remove the old value from the registry. ARG is not safer than ENV: it is visible in docker history --no-trunc. You find it in an image scan, or when a token that was rotated still works. Pass build secrets with --mount=type=secret, pass runtime secrets as environment variables from the platform's secret store, and scan the history of any image that was ever built with a credential in it."},
 ],
 "interview": [
  {"q": "What is the difference between an image and a container?",
   "a": "An image is an immutable set of read-only layers plus a config: the command, the working directory, the environment, the ports. A container is a running process started from that image, with a thin writable layer on top and its own namespaces and cgroup limits. You can start many containers from one image, and they share the read-only layers while each has its own writable one. Deleting a container deletes its writable layer and nothing else."},
  {"q": "How is a container different from a virtual machine?",
   "a": "A VM runs a guest kernel and a full operating system, so it boots in tens of seconds and costs hundreds of megabytes before your code starts. A container is a process on the host kernel with namespaces for isolation and cgroups for limits, so it starts in milliseconds. The trade is that containers share the kernel: the host's kernel version is the container's kernel version, a kernel vulnerability is a host problem, and you cannot run a different operating system inside a Linux container."},
  {"q": "Walk me through what the builder does with the cache.",
   "a": "It walks the Dockerfile from the top and for each instruction computes a cache key: the instruction itself, the parent layer, and for COPY or ADD a checksum of the files copied. A hit reuses the layer, a miss runs the instruction and invalidates every later layer. RUN is keyed on the command string only, so a network install can be served from a layer built months ago, and --no-cache is how you check. This is why dependencies go before source: a lockfile changes rarely, source changes constantly."},
  {"q": "Why is my image 1.2GB when the application is 4MB?",
   "a": "Because the build toolchain came along. A single stage image contains the compiler, the package manager cache, dev dependencies and the base OS, and a delete in a later layer does not remove the bytes from the earlier one. The fix is a multi-stage build: build in one stage, copy the artifact into a small runtime stage. Then look at the base: a full debian base is 120MB before you add anything, alpine is 7MB, distroless is around 20MB and has no shell. docker history names the layer responsible."},
  {"q": "A container exits with 137. What happened, and what do you check?",
   "a": "137 is 128 plus 9, so the process was killed with SIGKILL. Three usual causes: the kernel OOM killer because the cgroup memory limit was exceeded, docker stop reaching the end of its grace period because the app never handled SIGTERM, or an orchestrator killing it for the same reasons. docker inspect shows OOMKilled and the exit code, which separates the first from the others, and the restart count tells you how long it has been happening. If OOMKilled is false, look at the signal handling and the stop timeout before looking at memory."},
  {"q": "Two containers on the same host cannot reach each other by name. Why?",
   "a": "Because they are probably on the default bridge network, which has no embedded DNS. Name resolution works on a user-defined network, where Docker runs a DNS server and registers container names and network aliases. The fix is to create a network and attach both containers to it, or to use compose, which does that for you. The other common cause is that the code is calling 127.0.0.1, which inside a container means that container only, never the host and never a neighbour."},
  {"q": "How do you persist data, and how do you back it up?",
   "a": "A named volume for anything that must outlive the container, a bind mount for local development where you want to edit files on both sides, tmpfs for scratch data that should never touch disk. The volume is populated from the image once, when it is created, and never again, so baked config does not reappear. Backups are a throwaway container that mounts the volume read-only and tars it to a host path, run on a schedule, plus a restore that you have actually tested. Compose down -v deletes the volume, so that flag needs to be a deliberate act."},
  {"q": "Why does docker stop take ten seconds?",
   "a": "Because SIGTERM went to a process that did not act on it. Either the app has no SIGTERM handler, or PID 1 is /bin/sh from the shell form of CMD and the shell does not forward the signal to its child. Docker waits the grace period, ten seconds by default, then sends SIGKILL, and the container exits 137. The fix is the exec form so your process is PID 1, a handler that stops accepting, drains in-flight requests and exits 0, and a stop timeout that is longer than the drain but shorter than the platform's termination grace period."},
  {"q": "How would you take a container image from a laptop to production safely?",
   "a": "Build it reproducibly: a pinned base by digest, a lockfile, a multi-stage build, and a tag that includes the commit sha. Scan it in CI and fail on critical vulnerabilities you can fix. Run it as a non-root user with a read-only root filesystem, dropped capabilities and explicit resource limits, so a runaway process cannot take the node down. Give it a healthcheck and a real readiness signal, a SIGTERM handler that drains, and a log stream to stdout. Sign and verify the image if the registry supports it, and deploy the digest rather than a tag so what runs is what was tested."},
  {"q": "Compose or Kubernetes? When do you move?",
   "a": "Compose describes containers on one host: it starts them in order, wires the network and volumes, and is excellent for development and for small internal tools. It does not reschedule a failed container onto another machine, does not do rolling deploys across nodes, and has no scheduler. You move when you need more than one host, rolling updates with health gating, autoscaling, or per-service resource isolation across a fleet. The compose file usually survives the move, because the container contract it encodes, ports, env, healthcheck, volumes, is the same contract Kubernetes consumes."},
 ],
 "practice": [
  {"task": "Take a service you have already built and cut its image size by at least 70 percent, with docker history before and after as the evidence.",
   "good": "A measured before and after, a named culprit for the largest layer, and a multi-stage Dockerfile where the final stage contains the runtime and nothing else. A good answer also says what got harder: no shell for debugging, a native module that broke on musl, or a build arg that had to move to a secret."},
  {"task": "Write a compose stack with an API, Postgres and a worker, and prove it comes up clean from a cold machine with no volumes, no images cached and no manual steps.",
   "good": "One command that ends with every service healthy, a healthcheck on the database and a condition on the API, and a CI job that runs the same thing from scratch on every merge. A good answer shows the failure it prevents by removing the healthcheck and watching the API crash loop."},
  {"task": "Make a container stop in under two seconds without dropping an in-flight request, and prove it with a load generator during a rolling restart.",
   "good": "A SIGTERM handler that drains, the exec form of CMD so the signal arrives, a stop timeout that fits the drain, and a request counter showing zero non-200 responses across the restart. A good answer shows the exit code before and after, 137 and then 0, and explains where the ten seconds was going."},
 ],
 "next": [
  ("Docker, get started", "https://docs.docker.com/get-started/"),
  ("Best practices for writing Dockerfiles", "https://docs.docker.com/build/building/best-practices/"),
  ("Compose file reference", "https://docs.docker.com/reference/compose-file/"),
  ("OCI image format specification", "https://github.com/opencontainers/image-spec"),
 ],
}

COMPANY = [
 {"title": "An API team shipping an image on every merge",
  "context": "Eight engineers, one Node API, Postgres and Redis, about 400 requests a second at peak. The pipeline builds an image on every merge to main, pushes it to a registry, and a platform picks up the new tag and rolls it out. The Dockerfile is forty lines and nobody owns it. Every problem in this block came from those forty lines or from the pipeline around them, not from the application code.",
  "flow": [
   {"step": "Build once, in CI, with a registry cache so the expensive layers are reused across runs and across machines.",
    "code": r"""docker buildx build \
  --cache-from type=registry,ref=registry.example.com/api:buildcache \
  --cache-to type=registry,ref=registry.example.com/api:buildcache,mode=max \
  --platform linux/amd64 \
  -t registry.example.com/api:sha-$(git rev-parse --short HEAD) \
  --push .""",
    "lang": "bash"},
   {"step": "Tag with the commit, never with latest for anything that deploys, and record the digest the tag resolved to.",
    "code": r"""docker buildx imagetools inspect registry.example.com/api:sha-4f2c1ab \
  --format '{{.Manifest.Digest}}'
# sha256:9b2f0c1d...      <- this is what the platform deploys

# the deploy manifest carries the digest, not the tag
# image: registry.example.com/api@sha256:9b2f0c1d...""",
    "lang": "bash"},
   {"step": "Serve: a readiness endpoint that fails while draining, and a liveness endpoint that only says the process is alive.",
    "code": r"""app.get("/healthz", (req, res) => res.sendStatus(200));       // process alive
app.get("/readyz", (req, res) => {
  if (draining) return res.sendStatus(503);                     // stop routing here
  return pool.query("select 1").then(() => res.sendStatus(200), () => res.sendStatus(503));
});""",
    "lang": "js"},
   {"step": "Stop: exec form so the app is PID 1, a drain inside the grace period, and a preStop pause so the balancer stops first.",
    "code": r"""# Dockerfile
CMD ["node", "dist/server.js"]
STOPSIGNAL SIGTERM

# compose, for the staging box
stop_grace_period: 30s

# platform
terminationGracePeriodSeconds: 40
# preStop: sleep 5, then SIGTERM, then up to 30s to drain""",
    "lang": "bash"},
   {"step": "Operate: log to stdout, cap the log driver, set a memory limit that the JVM or node knows about, and keep the writable layer empty.",
    "code": r"""# /etc/docker/daemon.json
{ "log-driver": "json-file", "log-opts": { "max-size": "50m", "max-file": "5" } }

docker run -d --memory 512m --memory-swap 512m \
  --read-only --tmpfs /tmp \
  --user 10001 --cap-drop ALL \
  registry.example.com/api@sha256:9b2f0c1d...""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "Rollouts went from 40 seconds to nine minutes and the autoscaler started timing out",
    "why": "A Dockerfile change added a build stage that was never used in the final stage, so the image went from 240MB to 1.4GB. Every new node pulled 1.4GB before it could start a container, and the pull was slower than the scale-up timeout.",
    "fix": "A size budget in CI that fails the build above 400MB, docker history printed on every pull request that touches the Dockerfile, and a multi-stage build where the runtime stage copies one artifact."},
   {"what": "A restart at 3am brought back a bug that had been fixed two days earlier",
    "why": "The deployment referenced :latest. The node that restarted pulled whatever the tag pointed at, which was an image built from a branch that had been merged and reverted. Nothing in the deploy record named a digest.",
    "fix": "Deploy by digest, keep the tag as a human label only, and add an admission check that rejects any workload whose image is not pinned to a digest."},
   {"what": "The host filled its disk in one night and Postgres stopped accepting writes",
    "why": "The app wrote a log file inside the container's writable layer, and the daemon's json-file driver was unbounded as well. Neither had a ceiling, so the failure was a disk alert three hours after the cause.",
    "fix": "Log to stdout only, cap the driver with max-size and max-file, alert on container writable layer size, and make the root filesystem read-only so a stray file path fails at the write instead of at 3am."},
  ],
  "question": "Your pipeline builds an image on every merge. Tell me everything between that build and a request being served by the new version, and which of those steps you would instrument first.",
 },
 {"title": "Four people running internal tools on one machine",
  "context": "A data team runs six internal services on a single 16 core VM with compose: a Postgres, a Redis, a scheduler, two workers, and a dashboard. It is not glamorous and it is the right size for the team. Every container was started with a one line docker run copied from a blog post, and the compose file was written afterwards to make it repeatable. The incidents are the ones single-host setups actually have.",
  "flow": [
   {"step": "One compose file per environment, with the project name pinned so two checkouts cannot collide on volume and network names.",
    "code": r"""# docker-compose.yml
name: tools
services:
  db:
    image: postgres:16
    volumes: [pgdata:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 10
  worker:
    build: ./worker
    depends_on:
      db: {condition: service_healthy}
    restart: unless-stopped
volumes:
  pgdata:

docker compose -f docker-compose.yml up -d --wait""",
    "lang": "bash"},
   {"step": "Give every container a memory limit, because the default is the whole machine and one runaway worker takes the database with it.",
    "code": r"""services:
  worker:
    mem_limit: 1g
    memswap_limit: 1g
    cpus: 2.0
    restart: unless-stopped

# and check what it is actually using before the limit bites
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'""",
    "lang": "bash"},
   {"step": "Back up the volume on a schedule, and test the restore once, because a backup nobody has restored is a guess.",
    "code": r"""# 02:10 daily, from cron on the host
docker run --rm -v tools_pgdata:/data:ro -v /backups:/backup alpine \
  tar czf /backup/pg-$(date +%F).tgz -C /data .

# the restore, done once so it is known to work
docker run --rm -v tools_pgdata:/data -v /backups:/backup alpine \
  sh -c 'rm -rf /data/* && tar xzf /backup/pg-2026-12-20.tgz -C /data'""",
    "lang": "bash"},
   {"step": "Watch the host, not only the containers: disk, inode count, and the image and build cache that accumulate quietly.",
    "code": r"""df -h /var/lib/docker; df -i /var/lib/docker
docker system df
docker system prune -f --filter until=336h    # dangling images, stopped containers
docker builder prune -f --filter until=336h""",
    "lang": "bash"},
   {"step": "Update deliberately: pull, recreate one service, check it, then the next. Never a blind pull of everything at once.",
    "code": r"""docker compose pull db
docker compose up -d --no-deps db
docker compose logs --since 2m db | tail -20
docker exec db pg_isready -U postgres
# then the next service, and only after this one is healthy""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "The database was empty on a Monday morning",
    "why": "Someone ran docker compose down -v while clearing a broken stack. The -v deletes named volumes, and the only copy of the data was that volume.",
    "fix": "A nightly volume backup to a separate disk, a restore that has been rehearsed, and a wrapper script for teardown that refuses to run with -v unless an environment variable says it is intentional."},
   {"what": "One worker grew to 14GB of memory and the whole VM started swapping",
    "why": "The worker had no memory limit, so its cgroup limit was the machine. A batch job that read a large export into memory was allowed to take everything, and the database on the same host paid for it.",
    "fix": "mem_limit and cpus on every service, an alert at 80 percent of the limit, and a worker that streams its input instead of loading it. On one host, a limit is the only thing standing between one bad job and all six services."},
   {"what": "A nightly job ran twice and double counted a day of revenue",
    "why": "The container was restarted mid-run by an unrelated update, and the job had no record of what it had already processed, so it started from the beginning. The second run was correct by its own logic and wrong for the totals.",
    "fix": "Record the last processed id in a table, make the write idempotent on that id, and take a lock row so a second instance exits instead of racing. A restart is normal on one host; the job has to be built for it."},
  ],
  "question": "One machine runs six services. Which single failure would take the most down with it, and what would you change first with no budget for a second machine?",
 },
]

PROJECTS = [
 {"title": "Cut an existing image by 80 percent",
  "brief": "Take a service you already have, measure its image, and get it under 200MB without breaking the build. Keep the before and after as evidence: layer sizes, build times, vulnerability counts.",
  "time": "A weekend",
  "stack": "Docker with BuildKit, a Node or Python service, docker history, docker scout or trivy",
  "steps": [
   {"text": "Record the baseline first, so the improvement is a number and not an impression.",
    "code": r"""docker build -t app:before .
docker images app:before --format '{{.Size}}'
docker history --format '{{.Size}}\t{{.CreatedBy}}' app:before > before.txt
docker scout cves app:before --only-severity critical,high | tail -5"""},
   {"text": "Find the biggest layer and the biggest context, which are usually two different problems.",
    "code": r"""docker history --format '{{.Size}}\t{{.CreatedBy}}' app:before | head -5
docker build --progress=plain -t app:before . 2>&1 | grep "transferring context\""""},
   {"text": "Write the .dockerignore, then split the dependency layer from the source layer.",
    "code": r"""# .dockerignore
node_modules
.git
dist
.env*
*.log

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY src ./src"""},
   {"text": "Add the runtime stage, run as a non-root user, and pin the base by digest.",
    "code": r"""FROM gcr.io/distroless/nodejs22-debian12
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
USER nonroot
CMD ["dist/server.js"]"""},
   {"text": "Measure again, and write the two numbers down in the README so the next Dockerfile change has a budget to beat.",
    "code": r"""docker build -t app:after .
docker images app:after --format '{{.Size}}'          # 1.24GB -> 168MB
time docker build --no-cache -t app:after .           # 11m20s -> 1m05s
docker scout cves app:after --only-severity critical  # 4 -> 0"""}],
  "done": ["The image is under 200MB and the service still starts and serves traffic.",
           "A one line source change rebuilds in under 20 seconds with a warm cache.",
           "The runtime image has no shell and no compiler, and the process runs as a non-root user.",
           "before.txt and after.txt sit in the repo, so the size claim is checkable."],
  "learn": "That image size is a build design decision, not a base image choice, and that every claim about a Dockerfile should come with a measurement."},
 {"title": "A stack that comes up clean from nothing",
  "brief": "Compose file for an API, Postgres, Redis and a worker, with healthchecks, a seed script and a cold start that works on a machine that has never run it. One command, no manual steps, every service healthy.",
  "time": "Two evenings",
  "stack": "Docker Compose v2, Postgres 16, Redis 7, a small API you already have",
  "steps": [
   {"text": "Write the healthchecks first. A service is not ready because its container started.",
    "code": r"""healthcheck:
  test: ["CMD-SHELL", "pg_isready -U postgres"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 10s"""},
   {"text": "Gate startup on readiness, and make the API tolerate a late dependency as well, so a restart is not an outage.",
    "code": r"""depends_on:
  db: {condition: service_healthy}
  redis: {condition: service_healthy}"""},
   {"text": "Seed data through a one-shot service, not a manual command someone has to remember.",
    "code": r"""  seed:
    build: .
    command: ["node", "scripts/seed.js"]
    depends_on:
      db: {condition: service_healthy}
    restart: "no"

docker compose run --rm seed"""},
   {"text": "Pin the project name and the ports to loopback, so two checkouts and a colleague's machine do not fight.",
    "code": r"""name: shop
ports:
  - "127.0.0.1:3000:3000"
  - "127.0.0.1:5432:5432\""""},
   {"text": "Prove the cold start in CI, from a machine with no volumes and no images, and fail the build if it takes longer than the budget.",
    "code": r"""docker compose down -v --remove-orphans
docker system prune -f
time docker compose up -d --wait
docker compose ps --format '{{.Service}} {{.Health}}'   # all healthy"""}],
  "done": ["One command brings every service to healthy on a clean machine.",
           "A CI job runs the same cold start on every merge and fails on a non-zero exit.",
           "Removing the healthcheck makes the API crash loop, and the README says so.",
           "No port is published to anything but loopback, and the volumes are named."],
  "learn": "That startup order is a health problem rather than a timing problem, and that a compose file is documentation that executes."},
 {"title": "A container that dies well",
  "brief": "Give an API a shutdown it can be proud of: SIGTERM handled, readiness flipped to failing, in-flight requests drained, exit 0. Prove it with a load generator during a rolling restart, with a counter that shows zero failed requests.",
  "time": "A weekend",
  "stack": "Node or Go, Docker, a load generator (k6, hey or a bash loop), two replicas behind nginx",
  "steps": [
   {"text": "Reproduce the bad version first: shell form CMD, no handler, and count the failures during a restart.",
    "code": r"""CMD node dist/server.js          # shell form: PID 1 is /bin/sh
# during restart: 1,412 non-200 responses out of 20,000 requests"""},
   {"text": "Switch to the exec form and add a handler that stops accepting, waits for the balancer to notice, then drains.",
    "code": r"""CMD ["node", "dist/server.js"]

process.on("SIGTERM", async () => {
  draining = true;
  await sleep(3000);        // readiness fails, balancer stops routing
  server.close();
  await pool.end();
  process.exit(0);
});"""},
   {"text": "Set the budgets so they nest: drain shorter than the stop timeout, stop timeout shorter than the platform's grace period.",
    "code": r"""# Dockerfile
STOPSIGNAL SIGTERM
# compose
stop_grace_period: 30s
# platform
terminationGracePeriodSeconds: 40
# app: 3s wait + up to 20s of in-flight requests"""},
   {"text": "Prove the exit code changed, because 0 and 137 are different outcomes and only one of them means the drain finished.",
    "code": r"""docker inspect api --format '{{.State.ExitCode}}'
# before: 137      after: 0
docker events --filter container=api --format '{{.Time}} {{.Action}}'"""},
   {"text": "Run the restart under load and count failures, not log lines.",
    "code": r"""hey -z 60s -c 50 http://localhost:8080/health > load.txt
# before: 1,412 non-200    after: 0 non-200, p99 210ms"""}],
  "done": ["A rolling restart under 50 concurrent requests produces zero non-200 responses.",
           "The container exits 0 on stop, and the events log shows a gap between SIGTERM and exit rather than a kill.",
           "The three timeouts are written in one place, with a comment saying which must be smaller than which.",
           "The pre-fix behaviour is reproducible, so the fix has something to be measured against."],
  "learn": "That graceful shutdown is three coordinated timeouts and a signal, and that a deploy is a test you can run on a laptop."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "debugging",
 "debugging", "practical", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "Images are layers, containers are processes": {
  "svg": chain([
   {"t": "Image: layers and config", "s": "read-only tars, content addressed, shared between images", "f": "fails here: two images that look identical on disk differ in a base layer nobody pinned"},
   {"t": "Runtime creates the sandbox", "s": "new namespaces for pid, net, mount, uts, ipc, plus a cgroup", "f": "fails here: the process is not isolated from what you assumed, such as the host network"},
   {"t": "PID 1 inside the container", "s": "your entrypoint is the init process of that namespace", "f": "fails here: PID 1 ignores SIGTERM unless it handles it, so stop becomes a kill"},
   {"t": "Read-only layers plus a writable one", "s": "overlayfs joins them, writes land on the top layer", "f": "fails here: a file written to the layer is gone when the container is removed"},
   {"t": "Mounts", "s": "a volume or bind mount replaces the path in the layer", "f": "fails here: an existing volume is not repopulated from the image, so config changes never arrive"},
   {"t": "Exit", "s": "the process ends, the layer is discarded, the exit code is recorded", "f": "fails here: 137 looks like a crash and is often the grace period running out"},
  ]),
  "caption": "From an image on disk to a process that exits, and the six places the mental model usually breaks.",
  "steps": steps(
   ("Image: layers and config", "is a stack of read-only filesystem diffs plus the settings the runtime needs: entrypoint, cmd, env, workdir, ports", "a manifest of layer digests and a config JSON", "an unpinned base tag means the same Dockerfile builds a different filesystem next month, and nothing in the diff shows it"),
   ("Runtime creates the sandbox", "asks the kernel for namespaces and a cgroup, then starts one process inside them", "a process with its own pid table, network stack and mount view", "a container on the host network has no isolation for ports at all, which is a design decision that should be written down"),
   ("PID 1 inside the container", "is your entrypoint, and gets the special signal rules the kernel applies to init", "a process that must reap children and handle SIGTERM itself", "the shell form of CMD makes /bin/sh PID 1, the shell does not forward the signal, and docker stop ends in SIGKILL after ten seconds"),
   ("Read-only layers plus a writable one", "joins the image layers with a copy-on-write layer owned by this container", "a filesystem that looks complete and writes to the top layer", "the writable layer is deleted with the container, so a database or an uploaded file stored there disappears on the next deploy"),
   ("Mounts", "replace a path inside the container with a volume or a host directory", "the same path, backed by storage that outlives the container", "a named volume is populated from the image only when it is first created, so a config file baked into the image never appears in an existing volume"),
   ("Exit", "ends the process, records the exit code, and discards the writable layer", "an exit code and a final log stream", "137 with OOMKilled false is the grace period expiring, not a crash, and chasing a memory leak from that code wastes a night"),
  ),
 },
 "The Dockerfile, and why layer order decides build time": {
  "svg": chain([
   {"t": "Build context", "s": "the directory you pass to docker build, sent to the builder in full", "f": "fails here: 412MB of node_modules is uploaded on every build"},
   {"t": ".dockerignore", "s": "removes paths from the context before it is sent", "f": "fails here: a missing .env rule ships a credential inside the image"},
   {"t": "FROM, pinned base", "s": "pulls the base layers, which are cached by digest", "f": "fails here: a tag that moved gives a different base and an unexplained rebuild"},
   {"t": "COPY manifest, then install", "s": "the dependency layer, invalidated only when the lockfile changes", "f": "fails here: source copied first, so every change reinstalls everything"},
   {"t": "COPY source", "s": "a checksum of the copied files is the cache key", "f": "fails here: a generated file in the source busts the cache on every build"},
   {"t": "Final stage", "s": "copies one artifact into a small runtime image", "f": "fails here: a single stage ships the compiler, the dev dependencies and 1GB of cache"},
  ]),
  "caption": "The six steps of a build, and what each one costs when it is wrong.",
  "steps": steps(
   ("Build context", "is everything under the path you pass, tarred and handed to the builder before the first instruction runs", "a tarball, and a reported size", "a repository with node_modules and .git sends hundreds of megabytes on every build, and the transfer shows up as a slow first step rather than a slow instruction"),
   (".dockerignore", "filters the context and is read before anything is sent", "a smaller tarball, and fewer files that can leak", "without it, a .env or a private key that sits in the working tree is copied into a layer and pushed to a registry"),
   ("FROM, pinned base", "resolves the base image and reuses its layers from the local cache or the registry", "the starting filesystem for every later layer", "node:22 today and node:22 next month are different images, so a build that should be identical produces a different result with no code change"),
   ("COPY manifest, then install", "creates a layer keyed on the lockfile checksum, so it survives every source change", "installed dependencies in a cached layer", "copying the source before installing makes the dependency layer depend on source, and every one line change re-runs the install"),
   ("COPY source", "invalidates from here down, because the checksum of the copied files changed", "a layer with the application code", "a build that writes generated files into the source tree changes the checksum on the next run and never gets a cache hit"),
   ("Final stage", "copies only the artifact into a runtime base, leaving the toolchain behind", "the image that gets pushed and pulled", "a single stage image carries the compiler and the package cache, which is why the same application is 1.2GB instead of 168MB"),
  ),
 },
}}

VIDEOS = {
 "Images are layers, containers are processes": {
  "id": "dFGPOr_gInY", "title": "How Docker Containers Really Work: Namespaces & cgroups Explained",
  "channel": "Bit Byte Talks", "length": "10:39", "views": "85K",
  "why": "It takes the two kernel features apart on screen, namespaces for what the process can see and cgroups for what it can use, and then shows a container as a process rather than a small machine. Small channel at 85K views, and the clearest explanation of why there is no guest kernel.",
 },
 "The Dockerfile, and why layer order decides build time": {
  "id": "_nMpndIyaBU", "title": "Docker Crash Course #8 - Layer Caching",
  "channel": "Net Ninja", "length": "9:52", "views": "80K",
  "why": "Ten minutes on the cache with the layer list printed after each change, which is exactly the mental model you need to order a Dockerfile. It is from a beginner series, but the caching lesson is the part that survives.",
 },
 "Multi-stage builds and images small enough to ship": {
  "id": "t779DVjCKCs", "title": "Docker Image BEST Practices - From 1.2GB to 10MB",
  "channel": "Better Stack", "length": "7:15", "views": "450K",
  "why": "A real image goes from 1.2GB to 10MB on camera, with each step measured, which is the argument this page makes in one video. The numbers are the reason it has 450K views.",
 },
 "Volumes, bind mounts, and where state actually lives": {
  "id": "p2PH_YPCsis", "title": "Docker Volumes explained in 6 minutes",
  "channel": "TechWorld with Nana", "length": "6:03", "views": "354K",
  "why": "Six minutes that draw where the volume actually lives on the host and why it survives a container removal, which is the fact people get wrong. Old but still the shortest correct explanation.",
 },
 "Bridge networks, published ports, and service names": {
  "id": "bKFMS5C4CG0", "title": "Docker networking is CRAZY!! (you NEED to learn it)",
  "channel": "NetworkChuck", "length": "39:12", "views": "2.2M",
  "why": "Long, loud, and the only popular video that actually builds a network, joins containers to it and shows name resolution working. The 2.2M views are mostly people who had the same connection refused error.",
 },
 "Compose as the contract for a local stack": {
  "id": "SXwC9fSwct8", "title": "Ultimate Docker Compose Tutorial",
  "channel": "TechWorld with Nana", "length": "1:03:14", "views": "408K",
  "why": "An hour that builds a real multi-service stack, with the compose file written line by line and the containers inspected as they come up. Long, and the pacing is why it is still the reference walkthrough.",
 },
 "Debugging a container that misbehaves": {
  "id": "tLK9nNFHWH8", "title": "Debugging Docker Containers with docker exec and docker logs || Docker Tutorial 5",
  "channel": "TechWorld with Nana", "length": "10:19", "views": "80K",
  "why": "Ten minutes on logs, exec and inspecting a running container, with the container broken on purpose first. It predates distroless images, so pair it with the note that a shell is not always available.",
 },
 "Signals, PID 1, and graceful shutdown": {
  "id": "0pQxONR73f8", "title": "why don't signals work in docker?",
  "channel": "anthonywritescode", "length": "12:29", "views": "8.2K",
  "why": "It demonstrates the shell form of CMD swallowing SIGTERM, then shows the exec form fixing it, which is the whole bug in twelve minutes. A small channel at 8.2K views, and the only video here that shows the signal actually being lost.",
 },
}
