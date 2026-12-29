# Meshory Linux service deployment

## Status and scope

The repository now includes a systemd unit and an explicit Linux lifecycle
script for the authenticated Studio service. The service runs as the
`meshory` account, uses a root-only environment file, writes application data
only under `/var/lib/meshory`, and binds to `127.0.0.1:8765`. A separately
managed TLS reverse proxy is required before a desktop can use it remotely.

These files have only static contract tests in the current Windows environment.
The service has not been installed on Linux, deployed to Proxmox, exposed
through a proxy, or tested with a GPU. Do not treat the unit as a verified
production deployment.

## Requirements

- A Debian- or Ubuntu-based Linux VM or systemd-enabled LXC with Python 3.12,
  systemd, `uv`, and enough disk for the locked service environment and artifact
  quota. The default artifact quota is 10 GiB.
- A verified source checkout at
  `/opt/meshory/model-vault`. The current development branch is local because
  `codex/meshory-development` is synchronized through commit `266e726` as of
  2026-12-29. Verify the exact intended commit and a clean working tree on the
  deployment host; transfer a reviewed source snapshot when needed. Do not
  install from an older public remote branch and assume it contains these
  changes.
- For optional T4 inference, a separately provisioned NVIDIA driver and a
  compatible engine environment. The service base install is CPU-capable and
  does not install PyTorch, CUDA, or model weights.

A VM with explicit GPU passthrough is the simpler validation target. An LXC
requires host-approved device passthrough and permissions. This repository
does not change Proxmox host configuration, create containers, or attach GPUs.

## Install the CPU-capable service

Transfer the reviewed checkout to `/opt/meshory/model-vault`, then verify the
intended commit and a clean working tree. Install Python 3.12, systemd, and `uv`
using the target host's approved package procedures. The systemd script checks
for the checkout, Python, and `uv` before installing the locked base
dependencies.

From the checkout, run this command on the target host:

```sh
sudo scripts/meshory-systemd.sh install
```

The script creates the non-login `meshory` service account, the private data
directory, and `/etc/meshory/studio.env` with mode `0600`. It generates a
random bearer token without printing it, synchronizes `uv.lock`, installs the
unit, enables the service, and starts it. The unit binds to loopback and does
not expose port 8765 to the network. Confirm service state with:

```sh
sudo systemctl status meshory-studio.service --no-pager
sudo journalctl -u meshory-studio.service -n 100 --no-pager
sudo ss -ltnp
```

To connect the desktop, retrieve the token over an approved administrative
session and enter it in the Studio connection form. Do not place the token in
the checkout, shell history, service logs, or a ticket. The desktop requires
HTTPS and explicit remote-endpoint consent.

## Add remote HTTPS access

Keep Uvicorn bound to loopback. Configure an independently administered reverse
proxy with a trusted TLS certificate, an explicit hostname, request and rate
limits, and access rules that allow only intended clients. Forward the bearer
`Authorization` header to Uvicorn. Open the firewall only for the proxy's TLS
port. Do not expose port 8765 directly or use plain HTTP across the network.

The repository does not install a proxy, request a certificate, open firewall
ports, or select a DNS name. Those actions require the system administrator's
host-specific review.

## Update and rollback

1. Stop accepting new jobs and wait for running work to finish or cancel it.
2. Make and verify a backup of `/var/lib/meshory` on storage with sufficient
   free space. Keep the source checkout and any external model environment.
3. Stop the service, stage a reviewed checkout revision, and inspect its
   changes before replacing the active source.
4. Run `sudo scripts/meshory-systemd.sh update` from the staged checkout. It
   stops the service, performs `uv sync --locked`, reloads the unit, and starts
   the service again. If dependency synchronization fails, it leaves the
   service stopped for review.
5. Verify the service state and authenticated health response from the desktop.
   If the update fails, stop the service, restore the prior source revision and
   verified data backup, then run the update command again.

The systemd script does not create a data backup and does not migrate a
production service automatically. Test restore procedures with disposable data
before relying on them.

## Optional NVIDIA device setup

Complete CPU service validation first. On a VM, pass through each T4 through
the host's approved hypervisor procedure. On an LXC, have the administrator
configure and review the required device passthrough. Confirm that the Linux
host sees each device independently with `nvidia-smi`. The two 16 GiB cards do
not form one shared memory pool.

Select a reviewed TripoSR engine revision, Python version, PyTorch/CUDA wheel,
driver compatibility, and model revision for that host. Install the engine in
its separate virtual environment under `/var/lib/meshory` so the systemd
read-only policy does not expose or modify the source checkout. Configure
`MESHORY_TRIPOSR_ENABLED`, `MESHORY_TRIPOSR_PYTHON`, and
`MESHORY_TRIPOSR_WEIGHTS` in the root-only environment file. Restrict
`CUDA_VISIBLE_DEVICES` to one GPU per worker until per-device tests establish a
safe schedule. Restart the service and inspect `/v1/models` from the
authenticated desktop connection. Measure each device, CPU fallback, memory,
latency, cancellation, and out-of-memory recovery before production use.

No compatible CUDA/PyTorch/model combination or real T4 inference has been
verified in this repository environment. Do not install model weights or
enable the provider until the licenses and the target host's compatibility
matrix have been reviewed.

## Uninstall

Run the script from the checkout and type `UNINSTALL` when prompted:

```sh
sudo scripts/meshory-systemd.sh uninstall
```

This removes the systemd unit, generated token file, and service virtual
environment. It preserves `/var/lib/meshory`, the source checkout, and any
separate model environment. Revoke any token copied to a desktop. Removing the
environment file is not secure erasure of storage media. Review and remove
retained data separately when authorized.

## Current limitations

- Linux/systemd installation and shell action paths are not executed by the
  current Windows-only runner.
- No Proxmox VM/LXC has been provisioned or modified.
- No TLS proxy, public endpoint, firewall rule, NVIDIA driver, CUDA runtime,
  model weights, or GPU schedule has been configured.
- The service has no multi-node queue. Use one process per data directory.
- Real model inference, T4 performance, output quality, and remote TLS client
  acceptance remain open.
