"""Reproduce finite examples from What a Proof Lets a Paper Say, §§3–4.

This example checks the public review protocol on a synthetic note. The names in
the fixture stand for roles. It contributes no attestation to a real project.
"""
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2]))
from validate_radar import check_manuscript_review


def normalized_words(n, k):
    def append(w, counts):
        if len(w) == n*k:
            yield w
            return
        for j, value in enumerate(counts):
            if value < k and (not j or value < counts[j-1]):
                yield from append(w+(j+1,), counts[:j]+(value+1,)+counts[j+1:])
    yield from append((), (0,)*n)


def avoids(w):
    return all(a != c or len({a,b,d}) < 3 for a,b,c,d in combinations(w, 4))


def main():
    results = []
    for n,k in [(2,2),(2,4),(3,3),(4,3),(5,2)]:
        words = [w for w in normalized_words(n,k) if avoids(w)]
        results.append(len(words))
        if n == k == 2 and (1,2,1,2) not in words:
            raise ArithmeticError("Missing the two-letter exception")
    if results != [2,14,5,5,2]:
        raise ArithmeticError(results)
    print("Counts with a fixed order:", results)
    from fractions import Fraction
    a = Fraction(3,2)
    # Descending coefficients. Newton's identity gives the first two sums.
    p, q = (1,-a,0,a,-1), (1,-a,0,-a,1)
    def sums(c):
        return -c[1], c[1]**2 - 2*c[2]
    if sums(p) != sums(q) or p[-1] == q[-1]:
        raise ArithmeticError("The proposed pair does not separate the inputs")
    f = lambda y: y*y-a*y-2
    if not (a*a<4 and f(-2)>0>f(0) and f(2)<0<f(4)):
        raise ArithmeticError("Check the quadratic factors")
    print("Same sums:", *sums(p), "Different products:", p[-1], q[-1])
    report = json.loads((here/"review.json").read_bytes())
    note = (here/"claim.md").read_bytes()
    for text, expect in [(note,True),(note.replace(b"estimate",b"determine exactly"),False)]:
        errors = check_manuscript_review(report, hashlib.sha256(text).hexdigest())
        if (not errors) != expect:
            raise ValueError(errors)
        print("Declared review:", errors or "structure matches these bytes")
    print("Finite diagnostics only. See the paper for the general arguments.")


if __name__ == "__main__":
    main()
