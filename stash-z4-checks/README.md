# Bucket-size-four stash certificate

These files support the finite computation in Appendix I.6 of the paper.
They separate discovery from verification:

- `cert_gen.py` uses NumPy, floating-point arithmetic, and the Panjer
  recursion to generate a candidate 64-coordinate closure vector.
- `cert_verify.py` uses only the Python standard library. It parses every
  certificate value as a rational number, performs upward-rounded integer
  arithmetic on a `2^-96` grid, and computes compound-Poisson probabilities
  as exact finite sums of convolution powers. It checks conditions (C1)--(C3)
  from the closure proposition in that appendix.
- `certificate.json` is the generated certificate checked for this paper.

From this directory, run:

```sh
python3 cert_verify.py certificate.json
```

The checker should print `certificate valid`, the three minimum margins, and
the maximum certified moment. Regenerating the candidate requires NumPy:

```sh
python3 cert_gen.py > candidate.json
python3 cert_verify.py candidate.json
```

The verifier is the authoritative check. The generator diagnostics are
informational and are not trusted by the verifier.
