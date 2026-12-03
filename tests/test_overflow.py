import time

from control.hop import plan_hop
from control.overflow import should_leave
from control.types import Request, TrafficClass, Worker


def _req(cls: TrafficClass) -> Request:
    return Request(
        id="r1", tenant="t1", traffic_class=cls, prompt_tokens=100, max_tokens=50,
        deadline_at=time.monotonic() + 10,
    )


def test_429_never_overflows():
    assert not should_leave(429, _req(TrafficClass.INTERACTIVE))


def test_500_and_slice_oom_stay():
    assert not should_leave(500, _req(TrafficClass.INTERACTIVE))
    assert not should_leave("slice_oom", _req(TrafficClass.INTERACTIVE))


def test_503_leaves_only_for_interactive():
    assert should_leave(503, _req(TrafficClass.INTERACTIVE))
    assert should_leave(529, _req(TrafficClass.INTERACTIVE))
    assert not should_leave(503, _req(TrafficClass.BATCH))


def test_kv_tokens_free_uses_tokens_not_percent():
    w = Worker(id="w0", base_url="http://x", accelerator="nvidia-a10", kv_capacity_tokens=85_000, kv_usage=0.8)
    assert w.kv_tokens_free == 17_000


def test_plan_hop_prefers_recompute_on_slow_link():
    # 4k tokens × 56 KiB over 1 Gb/s vs a fast prefill destination
    assert plan_hop(tokens=4096, kv_bytes_per_token=57_344, link_bytes_per_s=125e6,
                    dst_prefill_tokens_per_s=20_000) == "recompute"
    assert plan_hop(tokens=4096, kv_bytes_per_token=57_344, link_bytes_per_s=25e9,
                    dst_prefill_tokens_per_s=20_000) == "transfer"
