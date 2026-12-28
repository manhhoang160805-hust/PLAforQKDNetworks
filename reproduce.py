"""Export aggregate demo data without a Streamlit server. Python 3.12+."""
import argparse
from dataclasses import asdict
from pathlib import Path

from config import QkdDecoyConfig
from core.cases import csv_bytes, matrix
from core.chip_study import repeat_reads
from core.lesson_otdr import lesson_otdr
from core.network_lab import EVENTS, run_schedule, stock_timeline
from core.qkd_decoy_finite_key import compute_decoy_bb84_finite_key


def tables():
    rows = matrix()
    if not all(r["Đúng dự kiến"] for r in rows):
        raise RuntimeError("Có phiên khác dự kiến. Hãy chạy lại bộ kiểm thử.")
    yield "sessions", rows
    yield "network", [{"schedule": event, "capacity": capacity, **asdict(r)}
                      for event in EVENTS for capacity in (2, 3)
                      for r in run_schedule(capacity, event)]
    yield "inventory", [{"policy": policy, **asdict(r)}
                        for policy in ("alternate", "reserve") for r in stock_timeline(policy=policy)]
    yield "chip", [repeat_reads(ber/100, 10, rep, bits)
                   for bits in (384, 768) for rep in (False, True) for ber in (0, 5, 10, 15)]
    yield "optical", [{"km": km, "seed": seed,
                       **{k: v for k, v in lesson_otdr(km, seed).items()
                          if k.startswith(("old_", "weighted_")) or k in ("repeats", "control_fibers")}}
                      for km in (20, 35, 40) for seed in (303, 503, 703, 903, 1103)]
    rows = []
    for n in (400, 17_135_999, 17_136_000, 17_149_537, 17_149_538, 100_000_000):
        for p in (.50, .75, .90):
            for count in (1, 2):
                r = compute_decoy_bb84_finite_key(20, n, QkdDecoyConfig(p_x_basis=p),
                                                  auth_otp_cost_bits=64 * count)
                rows.append(dict(km=20, pulses=n, p_x=p, tags=count,
                                 insufficient_samples=r.insufficient_samples,
                                 before_masks=r.raw_secret_key_bits,
                                 mask_bits=r.auth_otp_cost_bits, net=r.net_secret_key_bits))
    yield "budget", rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("exports"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in tables():
        target = args.output / (name + ".csv")
        target.write_bytes(csv_bytes(data))
        print(target, len(data))
