#!/usr/bin/env python3
"""Generate the floating-point closure vector for Appendix I.

This program is deliberately not the proof checker.  It uses NumPy and the
Panjer recursion to find a convenient candidate certificate.  cert_verify.py
then verifies the emitted rational decimal values with a separate,
standard-library-only, directed-rounding computation.
"""

import json
import math

import numpy as np

Z = 4
U = 7 / 5
H = 12
TYPES = [format(i, "06b") for i in range(64)]


def child(bit, typ):
    return bit + typ[:5]


def j_pmf(typ, nmax=800):
    ones = [i + 1 for i, bit in enumerate(typ) if bit == "1"]
    next_pos = 7
    while len(ones) < nmax + 1:
        ones.append(next_pos)
        next_pos += 1
    tail = [1.0] + [2.0 ** (-ones[j - 1]) for j in range(1, nmax + 2)]
    out = np.zeros(nmax + 1)
    for n in range(1, nmax + 1):
        out[n] = tail[n - 1] - tail[n]
    return out


def cp_pmf(typ, rate, nmax=240):
    jump = j_pmf(typ, nmax)
    out = np.zeros(nmax + 1)
    out[0] = math.exp(-rate)
    for n in range(1, nmax + 1):
        out[n] = rate / n * sum(
            j * jump[j] * out[n - j] for j in range(1, n + 1)
        )
    return out


def j_moment(typ):
    jump = j_pmf(typ)
    return float(np.dot(jump, np.array([U**n for n in range(len(jump))])))


def overflow_dist(total, kmax):
    out = np.zeros(kmax + 1)
    out[0] = total[: Z + 1].sum()
    for k in range(1, kmax + 1):
        out[k] = total[Z + k]
    return out


def conv3(first, second, third, nmax):
    return np.convolve(np.convolve(first, second), third)[: nmax + 1]


def main():
    batch = {typ: cp_pmf(typ, 0.5) for typ in TYPES}
    leaf = {typ: cp_pmf(typ, 1.0) for typ in TYPES}
    ej = {typ: j_moment(typ) for typ in TYPES}
    coeff = {
        typ: U ** (-Z) * math.exp(0.5 * (ej[typ] - 1)) for typ in TYPES
    }
    kfull = 4 * H + 8
    dist = {typ: overflow_dist(leaf[typ], kfull) for typ in TYPES}
    lower = {typ: np.array([1.0] + [0.0] * kfull) for typ in TYPES}

    def leaf_moment(typ):
        base = U ** (-Z) * math.exp(ej[typ] - 1)
        correction = sum(
            leaf[typ][n] * (1 - U ** (n - Z)) for n in range(Z)
        )
        return base + correction

    def c_value(typ, k):
        return sum(
            batch[typ][n] * (1 - U ** (n + k - Z))
            for n in range(max(0, Z - k))
        )

    def correction(left, right, typ):
        low_sum = np.convolve(left[:Z], right[:Z])
        return sum(
            low_sum[k] * c_value(typ, k)
            for k in range(min(Z, len(low_sum)))
        )

    moment = {typ: leaf_moment(typ) for typ in TYPES}
    maxima = [max(moment.values())]
    for _ in range(H):
        next_moment = {}
        next_dist = {}
        next_lower = {}
        for typ in TYPES:
            older, younger = child("1", typ), child("0", typ)
            next_moment[typ] = (
                coeff[typ] * moment[older] * moment[younger]
                + correction(dist[older], dist[younger], typ)
            )
            total = conv3(batch[typ], dist[older], dist[younger], Z + kfull)
            next_dist[typ] = overflow_dist(total, kfull)
            lower_total = conv3(
                batch[typ], lower[older], lower[younger], Z + kfull
            )
            next_lower[typ] = overflow_dist(lower_total, kfull)
        moment, dist, lower = next_moment, next_dist, next_lower
        maxima.append(max(moment.values()))

    at_h = np.array([moment[typ] for typ in TYPES])
    jacobian = np.zeros((64, 64))
    for row, typ in enumerate(TYPES):
        older, younger = child("1", typ), child("0", typ)
        jacobian[row, TYPES.index(older)] += coeff[typ] * moment[younger]
        jacobian[row, TYPES.index(younger)] += coeff[typ] * moment[older]
    eigenvalues, eigenvectors = np.linalg.eig(jacobian)
    index = int(np.argmax(eigenvalues.real))
    rho = float(eigenvalues[index].real)
    perron = np.abs(eigenvectors[:, index].real)
    perron /= perron.max()  # This is the normalization used in the appendix.
    closure = at_h + 0.005 * perron

    lower_b = np.array(
        [
            correction(lower[child("1", typ)], lower[child("0", typ)], typ)
            for typ in TYPES
        ]
    )
    image = np.array(
        [
            coeff[typ]
            * closure[TYPES.index(child("1", typ))]
            * closure[TYPES.index(child("0", typ))]
            for typ in TYPES
        ]
    ) + lower_b

    # Round upward at 12 decimal places.  The exact verifier treats these
    # strings as rationals and checks them independently.
    scale = 10**12
    values = {
        typ: f"{math.ceil(closure[i] * scale) / scale:.12f}"
        for i, typ in enumerate(TYPES)
    }
    certificate = {
        "schema": 1,
        "Z": Z,
        "u": "7/5",
        "H": H,
        "bar_r": "1.4726",
        "perron_normalization": "max(v_t)=1",
        "r": values,
        "generator_diagnostics": {
            "spectral_radius": f"{rho:.12f}",
            "max_r": f"{closure.max():.12f}",
            "min_float_slack": f"{(closure - image).min():.12f}",
            "height_maxima": [f"{value:.12f}" for value in maxima],
        },
    }
    print(json.dumps(certificate, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
