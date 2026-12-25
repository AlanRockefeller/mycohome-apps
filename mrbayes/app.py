"""A Bayesian tree with MrBayes. It writes the commands itself from the checked parameters."""

import re

from sequences import DNA, Alignment

GENERATION = re.compile(r"^\s+(\d+) -- [\[(]")


def run(job):
    given = job.params
    alignment = Alignment(job.inputs / "alignment.fasta", DNA)
    generations, seed = given["generations"], given["seed"]
    burnin = f"relburnin=yes burninfrac={given.get('burnin_fraction', 0.25)}"
    stop = ""
    if "stop_below" in given:
        stop = f" stoprule=yes stopval={given['stop_below']}"
    lines = [
        "#NEXUS",
        "begin data;",
        f"dimensions ntax={len(alignment.rows)} nchar={alignment.length};",
        "format datatype=dna missing=? gap=-;",
        "matrix",
        *(f"{name} {letters}" for name, letters in alignment.rows),
        ";",
        "end;",
        "begin mrbayes;",
        "set autoclose=yes nowarn=yes;",
        # Before the seed: any such setting uses up random numbers. More than one thread computes
        # the chains side by side, with the same results.
        *([f"set beaglethreadcount={job.cpus};"] if job.cpus > 1 else []),
        f"set seed={seed} swapseed={seed};",
        f"lset nst={given.get('substitution_types', '6')} rates={given.get('rates', 'gamma')};",
    ]
    if given.get("equal_frequencies", False):
        lines.append("prset statefreqpr=fixed(equal);")
    lines += [
        f"mcmc ngen={generations} nchains={given.get('chains', 4)} nruns={given.get('runs', 2)}"
        f" samplefreq={given.get('sample_every', 1000)} printfreq={max(1000, generations // 100)}"
        f" {burnin} mcmcdiagn=yes{stop};",
        f"sump {burnin};",
        f"sumt {burnin};",
        "quit;",
        "end;",
    ]
    source = job.work / "run.nex"
    source.write_text("\n".join(lines) + "\n")

    def watch(line):
        if match := GENERATION.match(line):
            job.progress(min(1.0, int(match[1]) / generations), f"generation {match[1]}")

    job.call("mb", source, watch=watch)
    alignment.restore_tree(job.work / "run.nex.con.tre", job.outputs / "consensus.nexus")
    for ending in ("pstat", "tstat", "vstat", "parts"):
        alignment.restore_text(job.work / f"run.nex.{ending}", job.outputs / f"{ending}.txt")
    diagnostics = job.work / "run.nex.mcmc"  # absent with a single run
    if diagnostics.exists():
        alignment.restore_text(diagnostics, job.outputs / "mcmc.txt")
    runs = given.get("runs", 2)
    for number in range(1, runs + 1):
        run = f"run.nex.run{number}" if runs > 1 else "run.nex"
        alignment.restore_text(job.work / f"{run}.p", job.outputs / f"run{number}.p")
        alignment.restore_tree(job.work / f"{run}.t", job.outputs / f"run{number}.t")
