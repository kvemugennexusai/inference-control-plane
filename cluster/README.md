# Cluster: how the engine comes up

Target: one Lambda Cloud instance (Lambda Stack image, NVIDIA drivers preinstalled).

| Phase | Instance | Mode |
|---|---|---|
| Develop | 1× GPU (e.g. A10 24 GB) | `MODE=shared-gpu`: two workers split one GPU |
| Final proof | 2× GPU (check current availability) | `MODE=dual-gpu`: one worker per GPU |

Steps (on the instance):

```bash
bash cluster/lambda/bootstrap.sh       # tailscale, vllm, model weights on persistent FS
MODE=dual-gpu bash cluster/lambda/start_workers.sh
bash cluster/lambda/smoke.sh
```

Then on the Mac set `ENGINE_HOST` in `.env` to the instance's Tailscale IP (`tailscale ip -4` on the instance).

**Cost:** attach a Lambda persistent filesystem for `HF_HOME` so weights survive instance termination. Terminate the instance when idle.

**Security:** workers bind to the Tailscale IP only. Don't open 8001/8002 in the Lambda firewall.
