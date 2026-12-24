"""Draft consensus sequences from one specimen's nanopore reads, with NGSpeciesID on one thread."""

import os
import re

from harness import JobError
from sequences import read_fasta

HEADER = re.compile(r"consensus_cl_id_(\d+)_total_supporting_reads_(\d+)")
OPTIONS = {
    "min_quality": "--q",
    "target_length": "--m",
    "length_deviation": "--s",
    "sample_size": "--sample_size",
    "seed": "--seed",
    "abundance_ratio": "--abundance_ratio",
    "rc_identity_threshold": "--rc_identity_threshold",
    "mapped_threshold": "--mapped_threshold",
    "aligned_threshold": "--aligned_threshold",
    "primer_max_errors": "--primer_max_ed",
    "trim_window": "--trim_window",
}


def read_fastq(path):
    """The reads as (name, letters, qualities)."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        raise JobError(f"{path.name} is not plain text") from None
    while lines and not lines[-1].strip():
        lines.pop()
    found = []
    for start in range(0, len(lines), 4):
        record = [line.strip() for line in lines[start : start + 4]]
        if len(record) < 4 or record[0][:1] != "@" or record[2][:1] != "+":
            raise JobError(f"{path.name} is not a FASTQ file with four lines per read")
        name = (record[0][1:].split() or [""])[0]
        if name.startswith("CLUSTER_BOUNDARY"):  # MycoMap puts these between clusters
            continue
        if len(record[1]) != len(record[3]):
            raise JobError(f"read {name[:100]} has {len(record[1])} letters and"
                           f" {len(record[3])} qualities")  # fmt: skip
        found.append((name, record[1], record[3]))
    if not found:
        raise JobError(f"{path.name} contains no reads")
    return found


def run(job):
    given = job.params
    if ("target_length" in given) != ("length_deviation" in given):
        raise JobError("target_length and length_deviation must be given together")
    reads = read_fastq(job.inputs / "reads.fastq")
    # Some basecallers put tabs in the names, which would break the table of clusters.
    names = {f"R{n:07}": name for n, (name, _, _) in enumerate(reads, 1)}
    source = job.work / "reads.fastq"
    source.write_text(
        "".join(
            f"@{plain}\n{letters}\n+\n{qualities}\n"
            for plain, (_, letters, qualities) in zip(names, reads, strict=True)
        )
    )
    command = ["NGSpeciesID", "--ont", "--consensus", "--t", 1]
    command += ["--fastq", source, "--outfolder", job.work / "run"]
    for name, option in OPTIONS.items():
        if name in given:
            command += [option, given[name]]
    primers = job.inputs / "primers.fasta"
    if primers.exists():
        checked = job.work / "primers.fasta"
        checked.write_text(
            "".join(f">P{n}\n{letters}\n" for n, (_, letters) in enumerate(read_fasta(primers), 1))
        )
        command += ["--primer_file", checked]
    job.progress(note=f"clustering {len(reads)} reads")
    temporary = job.work / "tmp"
    temporary.mkdir()
    os.environ["TMPDIR"] = str(temporary)
    job.call(*command)

    found = []
    for path in (job.work / "run").glob("consensus_reference_*.fasta"):
        for header, letters in read_fasta(path):
            cluster, support = map(int, HEADER.search(header).groups())
            found.append((-support, cluster, letters))
    if not found:
        raise JobError("no group of similar reads was large enough for a consensus")
    label = f"{given['sample_name']}_" if "sample_name" in given else ""
    with (job.outputs / "consensus.fasta").open("w") as target:
        for support, cluster, letters in sorted(found):
            target.write(f">{label}cluster{cluster} reads={-support} of={len(reads)}\n{letters}\n")
    with (job.outputs / "clusters.tsv").open("w") as target:
        target.write("cluster\tread\n")
        for line in (job.work / "run/final_clusters.tsv").read_text().splitlines():
            cluster, plain = line.split("\t")[:2]
            target.write(f"{cluster}\t{names[plain]}\n")
