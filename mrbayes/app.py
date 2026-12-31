"""A Bayesian tree with MrBayes. It writes the commands itself from the checked parameters.

With several processors, as many processes share out the chains and exchange their states through
MPI. That is faster than threads. Each process draws its own random numbers, so a seed gives the
same result only on the same number of processes.
"""

import re

from sequences import DNA, Alignment

GENERATION = re.compile(r"^\s+(\d+) -- [\[(]")


def run(job):
    given = job.params
    alignment = Alignment(job.inputs / "alignment.fasta", DNA)
    generations, seed = given["generations"], given["seed"]
    burnin = f"relburnin=yes burninfrac={given.get('burnin_fraction', 0.25)}"
    chains, runs = given.get("chains", 4), given.get("runs", 2)
    cpus = min(job.cpus, given.get("threads", job.cpus))
    # MrBayes wants every process to have equally many chains.
    processes = max(n for n in range(1, cpus + 1) if chains * runs % n == 0)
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
        # Threads, where processes can't share the chains equally, don't change the result. Before
        # the seed: any such setting uses up random numbers.
        *([f"set beaglethreadcount={cpus};"] if processes == 1 < cpus else []),
        f"set seed={seed} swapseed={seed};",
        f"lset nst={given.get('substitution_types', '6')} rates={given.get('rates', 'gamma')};",
    ]
    if given.get("equal_frequencies", False):
        lines.append("prset statefreqpr=fixed(equal);")
    lines += [
        f"mcmc ngen={generations} nchains={chains} nruns={runs}"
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

    command = ["mb", source]
    if processes > 1:
        # Without a network there is no host name to look up, so it is told to use lo.
        command = [
            "mpiexec.hydra", "-launcher", "fork", "-iface", "lo", "-n", processes, "mb-mpi", source,
        ]  # fmt: skip
        print(f"{processes} processes share {chains * runs} chains", flush=True)
    job.call(*command, watch=watch)
    alignment.restore_tree(job.work / "run.nex.con.tre", job.outputs / "consensus.nexus")
    for ending in ("pstat", "tstat", "vstat", "parts"):
        alignment.restore_text(job.work / f"run.nex.{ending}", job.outputs / f"{ending}.txt")
    diagnostics = job.work / "run.nex.mcmc"  # absent with a single run
    if diagnostics.exists():
        alignment.restore_text(diagnostics, job.outputs / "mcmc.txt")
    for number in range(1, runs + 1):
        run = f"run.nex.run{number}" if runs > 1 else "run.nex"
        alignment.restore_text(job.work / f"{run}.p", job.outputs / f"run{number}.p")
        alignment.restore_tree(job.work / f"{run}.t", job.outputs / f"run{number}.t")
