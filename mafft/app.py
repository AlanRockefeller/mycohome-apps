"""Align sequences with MAFFT, on one thread so that every computer gives the same alignment."""

from harness import JobError
from sequences import read_fasta

STRATEGIES = {
    "auto": ["--auto"],
    "fft-ns-1": ["--retree", "1"],
    "fft-ns-2": ["--retree", "2"],
    "l-ins-i": ["--localpair"],
    "g-ins-i": ["--globalpair"],
    "e-ins-i": ["--genafpair"],
}
DIRECTIONS = {
    "keep": [],
    "fast": ["--adjustdirection"],
    "accurate": ["--adjustdirectionaccurately"],
}


def run(job):
    given = job.params
    source = job.inputs / "sequences.fasta"
    found = read_fasta(source)
    if len(found) < 2:
        raise JobError(f"an alignment needs at least 2 sequences; there are {len(found)}")
    strategy = given.get("strategy", "auto")
    command = ["mafft", "--thread", 1, *STRATEGIES[strategy]]
    if strategy != "auto":
        command += ["--maxiterate", given.get("iterations", 0)]
    elif "iterations" in given:
        raise JobError("iterations cannot be chosen when the strategy is auto")
    command += DIRECTIONS[given.get("direction", "keep")]
    for name, option in (("gap_open", "--op"), ("gap_extend", "--ep")):
        if name in given:
            command += [option, given[name]]
    job.progress(note=f"aligning {len(found)} sequences")
    target = job.outputs / "alignment.fasta"
    job.call(*command, source, output=target)
    if len(read_fasta(target)) != len(found):
        raise JobError("MAFFT did not return every sequence")
