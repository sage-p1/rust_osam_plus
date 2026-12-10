#!/usr/bin/env python3
"""Independent exact verifier for the Appendix-I Z=4 certificate.

All inputs in certificate.json are parsed as rational numbers.  This checker
uses integer, upward-rounded fixed-point arithmetic on a 2^-96 grid.  Its
compound-Poisson probabilities are computed as exact finite sums of
convolution powers, rather than with the generator's Panjer recursion.
"""

import argparse
import json
from fractions import Fraction

Z = 4
H = 12
U = Fraction(7, 5)
BITS = 96
SCALE = 1 << BITS
TYPES = [format(i, "06b") for i in range(64)]


def ceil_fraction(value):
    return (value.numerator * SCALE + value.denominator - 1) // value.denominator


def as_fraction(value):
    if isinstance(value, str) and "/" in value:
        numerator, denominator = value.split("/", 1)
        return Fraction(int(numerator), int(denominator))
    return Fraction(str(value))


def exp_upper(value):
    """A rational upper bound on exp(value), for rational value."""
    if value < 0:
        # Every finite Taylor sum is a strict lower bound on exp(-value).
        x = -value
        term = Fraction(1)
        lower = Fraction(1)
        for n in range(1, 140):
            term *= x / n
            lower += term
        return 1 / lower
    term = Fraction(1)
    partial = Fraction(1)
    for n in range(1, 140):
        term *= value / n
        partial += term
    next_term = term * value / 140
    ratio = value / 141
    if ratio >= 1:
        raise ValueError("Taylor cutoff is too small")
    return partial + next_term / (1 - ratio)


def child(bit, typ):
    return bit + typ[:5]


def survival(typ, j):
    """Return Pr[J_typ - 1 >= j] exactly."""
    if j == 0:
        return Fraction(1)
    positions = [i + 1 for i, bit in enumerate(typ) if bit == "1"]
    if j <= len(positions):
        position = positions[j - 1]
    else:
        position = 6 + j - len(positions)
    return Fraction(1, 1 << position)


def jump_pmf(typ, nmax):
    out = [Fraction(0) for _ in range(nmax + 1)]
    for n in range(1, nmax + 1):
        out[n] = survival(typ, n - 1) - survival(typ, n)
    return out


def jump_moment(typ):
    positions = [i + 1 for i, bit in enumerate(typ) if bit == "1"]
    count = len(positions)
    finite = sum(U**j * Fraction(1, 1 << positions[j - 1]) for j in range(1, count + 1))
    tail = U ** (count + 1) / (128 * (1 - U / 2))
    return U + (U - 1) * (finite + tail)


def convolve_exact(left, right, nmax):
    out = [Fraction(0) for _ in range(nmax + 1)]
    for i, a in enumerate(left):
        if not a:
            continue
        for j, b in enumerate(right[: nmax - i + 1]):
            if b:
                out[i + j] += a * b
    return out


def compound_poisson_coefficients(typ, rate, nmax):
    """q_n such that Pr[CP(rate,J)=n] = exp(-rate) q_n."""
    jump = jump_pmf(typ, nmax)
    power = [Fraction(0) for _ in range(nmax + 1)]
    power[0] = Fraction(1)
    out = [Fraction(0) for _ in range(nmax + 1)]
    weight = Fraction(1)
    for count in range(nmax + 1):
        for n in range(nmax + 1):
            out[n] += weight * power[n]
        if count == nmax:
            break
        power = convolve_exact(power, jump, nmax)
        weight *= rate / (count + 1)
    return out


def probability_upper(coefficients, rate):
    exponential = exp_upper(-rate)
    return [ceil_fraction(exponential * value) for value in coefficients]


def convolve_upper(left, right, nmax):
    out = [0 for _ in range(nmax + 1)]
    for n in range(nmax + 1):
        numerator = 0
        start = max(0, n - (len(right) - 1))
        stop = min(n, len(left) - 1)
        for i in range(start, stop + 1):
            numerator += left[i] * right[n - i]
        out[n] = (numerator + SCALE - 1) // SCALE
    return out


def overflow_upper(batch, older, younger, kmax):
    total_max = Z + kmax
    pair = convolve_upper(older, younger, total_max)
    total = convolve_upper(batch, pair, total_max)
    out = [0 for _ in range(kmax + 1)]
    out[0] = sum(total[: Z + 1])
    for k in range(1, kmax + 1):
        out[k] = total[Z + k]
    return out


def mul_upper(first, second):
    return (first * second + SCALE - 1) // SCALE


def correction_upper(older, younger, c_values):
    low_sum = convolve_upper(older[:Z], younger[:Z], Z - 1)
    numerator = sum(low_sum[k] * c_values[k] for k in range(Z))
    return (numerator + SCALE - 1) // SCALE


def verify(certificate):
    if certificate.get("schema") != 1:
        raise ValueError("unsupported certificate schema")
    if certificate.get("Z") != Z or certificate.get("H") != H:
        raise ValueError("certificate parameters do not match the proof")
    if as_fraction(certificate.get("u")) != U:
        raise ValueError("certificate uses the wrong moment parameter")
    if certificate.get("perron_normalization") != "max(v_t)=1":
        raise ValueError("certificate does not state the required normalization")
    if set(certificate.get("r", {})) != set(TYPES):
        raise ValueError("certificate must contain all 64 closure coordinates")

    r = {typ: as_fraction(certificate["r"][typ]) for typ in TYPES}
    bar_r = as_fraction(certificate["bar_r"])
    nmax = 4 * H + 3 + Z

    batch = {}
    leaf = {}
    coefficient = {}
    leaf_moment = {}
    c_values = {}
    for typ in TYPES:
        batch[typ] = probability_upper(
            compound_poisson_coefficients(typ, Fraction(1, 2), nmax),
            Fraction(1, 2),
        )
        leaf[typ] = probability_upper(
            compound_poisson_coefficients(typ, Fraction(1), nmax), Fraction(1)
        )
        ej = jump_moment(typ)
        coefficient[typ] = ceil_fraction(U ** (-Z) * exp_upper((ej - 1) / 2))
        base = U ** (-Z) * exp_upper(ej - 1)
        correction = sum(
            Fraction(leaf[typ][n], SCALE) * (1 - U ** (n - Z))
            for n in range(Z)
        )
        leaf_moment[typ] = ceil_fraction(base + correction)
        c_values[typ] = [
            ceil_fraction(
                sum(
                    Fraction(batch[typ][n], SCALE)
                    * (1 - U ** (n + k - Z))
                    for n in range(Z - k)
                )
            )
            for k in range(Z)
        ]

    k0 = 4 * H + 3
    dist = {}
    lower = {}
    for typ in TYPES:
        dist[typ] = [0 for _ in range(k0 + 1)]
        dist[typ][0] = sum(leaf[typ][: Z + 1])
        for k in range(1, k0 + 1):
            dist[typ][k] = leaf[typ][Z + k]
        lower[typ] = [SCALE] + [0 for _ in range(k0)]

    moment = dict(leaf_moment)
    all_moments = [dict(moment)]
    for height in range(H):
        next_k = 4 * (H - height - 1) + 3
        next_dist = {}
        next_lower = {}
        next_moment = {}
        for typ in TYPES:
            older, younger = child("1", typ), child("0", typ)
            b_value = correction_upper(
                dist[older], dist[younger], c_values[typ]
            )
            product = mul_upper(moment[older], moment[younger])
            next_moment[typ] = mul_upper(coefficient[typ], product) + b_value
            next_dist[typ] = overflow_upper(
                batch[typ], dist[older], dist[younger], next_k
            )
            next_lower[typ] = overflow_upper(
                batch[typ], lower[older], lower[younger], next_k
            )
        dist, lower, moment = next_dist, next_lower, next_moment
        all_moments.append(dict(moment))

    # C1 and C2.
    c1_margin = min(
        bar_r - Fraction(value, SCALE)
        for row in all_moments
        for value in row.values()
    )
    c2_margin = min(r[typ] - Fraction(moment[typ], SCALE) for typ in TYPES)

    # C3, with an independently propagated lower process.
    c3_margins = []
    for typ in TYPES:
        older, younger = child("1", typ), child("0", typ)
        lower_b = correction_upper(lower[older], lower[younger], c_values[typ])
        image_upper = (
            Fraction(coefficient[typ], SCALE) * r[older] * r[younger]
            + Fraction(lower_b, SCALE)
        )
        c3_margins.append(r[typ] - image_upper)
    c3_margin = min(c3_margins)

    if c1_margin < 0:
        raise AssertionError(f"C1 failed by {-float(c1_margin):.6g}")
    if c2_margin < 0:
        raise AssertionError(f"C2 failed by {-float(c2_margin):.6g}")
    if c3_margin < 0:
        raise AssertionError(f"C3 failed by {-float(c3_margin):.6g}")

    print("certificate valid")
    print(f"grid: 2^-{BITS}")
    print(f"C1 minimum margin: {float(c1_margin):.12g}")
    print(f"C2 minimum margin: {float(c2_margin):.12g}")
    print(f"C3 minimum margin: {float(c3_margin):.12g}")
    print(
        "maximum certified moment: "
        f"{max(value for row in all_moments for value in row.values()) / SCALE:.12f}"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("certificate", nargs="?", default="certificate.json")
    args = parser.parse_args()
    with open(args.certificate, "r", encoding="utf-8") as handle:
        verify(json.load(handle))


if __name__ == "__main__":
    main()
