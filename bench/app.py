"""A fixed amount of work with a known answer.

It scores a local alignment of two made-up sequences, in plain Python on one core. The time shows
how fast a computer is, and a wrong answer shows that it cannot be trusted with real work.
"""

import json

from harness import JobError

LENGTH = 700
ANSWER = 322


def sequence(seed):
    letters = []
    for _ in range(LENGTH):
        seed = (seed * 1103515245 + 12345) % 2**31
        letters.append("ACGT"[seed >> 16 & 3])
    return letters


def score(first, second):
    best = 0
    above = [0] * (len(second) + 1)
    for a in first:
        row = [0]
        left = diagonal = 0
        for b, up in zip(second, above[1:], strict=True):
            left = max(0, diagonal + (2 if a == b else -1), up - 2, left - 2)
            diagonal = up
            row.append(left)
            if left > best:
                best = left
        above = row
    return best


def run(job):
    rounds = job.params.get("rounds", 1)
    for done in range(rounds):
        found = score(sequence(1), sequence(2))
        if found != ANSWER:
            raise JobError(f"wrong answer: {found} instead of {ANSWER}")
        job.progress((done + 1) / rounds)
    result = {"answer": ANSWER, "rounds": rounds}
    (job.outputs / "bench.json").write_text(json.dumps(result) + "\n")
