"""Reliability of simulated SRAM reads with fixed, repeatable enrollment."""
from math import sqrt
import numpy as np

from config import PufConfig
from core.puf_fuzzy_extractor import PufFuzzyExtractor, SiliconSramPuf


def wilson95(hits, count):
    """Wilson interval for a binomial proportion, not an authentication guarantee."""
    if not 0 <= hits <= count or count <= 0:
        raise ValueError("Kiểm tra số lượt đúng và tổng số lượt.")
    z = 1.959963984540054
    p = hits / count
    c = p + z*z / (2*count)
    h = z * sqrt(p * (1-p) / count + z*z / (4*count*count))
    d = 1 + z*z / count
    return (0 if hits == 0 else max(0, (c-h)/d),
            1 if hits == count else min(1, (c+h)/d))


def repeat_reads(ber, repeats, rep=True, bits=384, seed=17):
    """Only return aggregate counts. Use the same chip and varying thermal noise."""
    if (type(repeats) is not int or not 1 <= repeats <= 200 or bits not in (384, 768)
            or not 0 <= ber <= .5 or type(seed) is not int or seed < 0):
        raise ValueError("Kiểm tra BER, số lần đọc và độ dài cấu hình.")
    fe = PufFuzzyExtractor(PufConfig(output_key_bits=bits, use_repetition_3=rep))
    chip = SiliconSramPuf("A1", seed=101)
    n = fe.raw_bits_required
    clean = chip.query(17, n)
    rng, helper_rng = np.random.default_rng(seed).spawn(2)
    k, helper = fe.generate(clean, helper_rng)
    hits = 0
    distances = []
    for _ in range(repeats):
        observed = chip.query(17, n, ber, rng)
        distances.append(int(np.count_nonzero(clean != observed)))
        hits += int(np.array_equal(k, fe.reproduce(observed, helper)))
    low, high = wilson95(hits, repeats)
    return {"Mã": "Rep3 + Golay" if rep else "Golay", "Đầu ra (bit)": bits, "Số ô": n,
            "BER đặt": ber, "BER quan sát": sum(distances) / (n * repeats),
            "Ô lệch lượt đầu": distances[0], "Số lần khớp": hits, "Số lần đọc": repeats,
            "Tỷ lệ khớp": hits / repeats, "Cận dưới 95%": low, "Cận trên 95%": high,
            "P giải mã đúng lý thuyết": 1 - fe.theoretical_failure_probability(ber),
            "Seed": seed}
