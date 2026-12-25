"""A maximum likelihood tree with bootstrap support from RAxML-NG."""

import re

from harness import JobError
from sequences import DNA, PROTEIN, Alignment

STEP = re.compile(r"^\[\d+:\d+:\d+")
CHOICES = "criterion=bic/rhas=G,R,I+G,I+R/freerate-categories=2-5"


def run(job):
    given = job.params
    kind = given.get("sequence_type", "DNA")
    alignment = Alignment(job.inputs / "alignment.fasta", DNA if kind == "DNA" else PROTEIN)
    source = job.work / "alignment.fasta"
    alignment.write_fasta(source)

    def watch(line):
        if STEP.match(line):
            job.progress(note=line.strip())

    common = ["--threads", job.cpus, "--seed", given["seed"], "--redo"]
    model = given.get("model", "auto")
    if model == "auto":
        job.progress(note="choosing a model")
        job.call(
            "raxml-ng", "--moose", "--msa", source, "--data-type", "DNA" if kind == "DNA" else "AA",
            "--moose-options", CHOICES, "--prefix", job.work / "model", *common, watch=watch,
        )  # fmt: skip
        # One line such as: TN93+FO+I+R2, noname = 1-544
        model = (job.work / "model.raxml.moose.bestModel").read_text().split(",")[0].strip()
    trees = [
        f"{word}{{{count}}}"
        for word, count in (
            ("pars", given.get("parsimony_trees", 10)), ("rand", given.get("random_trees", 10)),
        ) if count
    ]  # fmt: skip
    if not trees:
        raise JobError("ask for at least one starting tree")
    metrics = given.get("support", ["fbp"])
    job.call(
        "raxml-ng", "--all", "--msa", source, "--model", model, "--prefix", job.work / "run",
        "--tree", ",".join(trees), "--bs-trees", f"autoMRE{{{given.get('max_bootstraps', 1000)}}}",
        "--bs-cutoff", given.get("bootstrap_cutoff", 0.03), "--bs-metric", ",".join(metrics),
        "--stop-rule", given.get("stop_rule", "off"), *common, watch=watch,
    )  # fmt: skip
    for metric in metrics:
        source = job.work / f"run.raxml.support{metric.upper()}"
        if not source.exists():  # with one metric there is no ending
            source = job.work / "run.raxml.support"
        alignment.restore_tree(source, job.outputs / f"support-{metric}.newick")
    alignment.restore_tree(job.work / "run.raxml.bestTree", job.outputs / "tree.newick")
    alignment.restore_tree(job.work / "run.raxml.bootstraps", job.outputs / "bootstraps.newick")
    alignment.restore_text(job.work / "run.raxml.log", job.outputs / "report.txt")
    (job.outputs / "model.txt").write_bytes((job.work / "run.raxml.bestModel").read_bytes())
