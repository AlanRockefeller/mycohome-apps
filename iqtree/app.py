"""A maximum likelihood tree with IQ-TREE."""

import re

from harness import JobError
from sequences import DNA, PROTEIN, Alignment

STEP = re.compile(r"Iteration \d+ / LogL|^(ModelFinder will|Best-fit model|Generating \d+ samples)")


def run(job):
    given = job.params
    kind = given.get("sequence_type", "DNA")
    alignment = Alignment(job.inputs / "alignment.fasta", DNA if kind == "DNA" else PROTEIN)
    source = job.work / "alignment.fasta"
    alignment.write_fasta(source)
    bootstrap, alrt = given.get("ultrafast_bootstrap", 1000), given.get("alrt", 1000)
    for name, value in (("ultrafast_bootstrap", bootstrap), ("alrt", alrt)):
        if 0 < value < 1000:
            raise JobError(f"{name} must be 0 or at least 1000")
    if "search_iterations" in given and bootstrap:
        raise JobError("search_iterations needs ultrafast_bootstrap 0, which has its own rule")
    threads = min(job.cpus, given.get("threads", job.cpus))
    command = [
        "iqtree3", "-s", source, "-st", "DNA" if kind == "DNA" else "AA",
        "-m", given.get("model", "MFP"), "-T", threads, "--seed", given["seed"],
        "--prefix", job.work / "run",
    ]  # fmt: skip
    if "search_iterations" in given:
        command += ["-n", given["search_iterations"]]
    if bootstrap:
        command += ["-B", bootstrap]
        if given.get("bnni", False):
            command += ["--bnni"]
    if alrt:
        command += ["--alrt", alrt]

    def watch(line):
        if STEP.search(line):
            job.progress(note=line.strip())

    job.call(*command, watch=watch)
    alignment.restore_tree(job.work / "run.treefile", job.outputs / "tree.newick")
    alignment.restore_text(job.work / "run.iqtree", job.outputs / "report.txt")
    if bootstrap:
        alignment.restore_tree(job.work / "run.contree", job.outputs / "consensus.newick")
