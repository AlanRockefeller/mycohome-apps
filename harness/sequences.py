"""Reading FASTA files for tree programs, and keeping sequence names intact.

Tree programs disagree about which characters a name may contain, and some quietly change it. So
they are given plain names such as S000001, and the real ones are put back into what they write.
"""

import re

from harness import JobError

_PLAIN = re.compile(r"[A-Za-z0-9_.|/-]+")
_STAND_IN = re.compile(r"\bS[0-9]{6}\b")


def read_fasta(path):
    """The sequences as (name, letters), in order."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        raise JobError(f"{path.name} is not plain text") from None
    found = []
    for line in lines:
        if line.startswith(">"):
            found.append((" ".join(line[1:].split()), []))
        elif line.strip():
            if not found:
                raise JobError(f"{path.name} is not a FASTA file: it must start with >")
            found[-1][1].append("".join(line.split()))
    return [(name, "".join(parts)) for name, parts in found]


class Alignment:
    """Aligned sequences under stand-in names."""

    def __init__(self, path, letters, at_least=4):
        found = read_fasta(path)
        if len(found) < at_least:
            raise JobError(f"a tree needs at least {at_least} sequences; there are {len(found)}")
        seen = set()
        for name, sequence in found:
            shown = name[:100]
            if not name:
                raise JobError("a sequence has no name")
            if name in seen:
                raise JobError(f"two sequences are named {shown}")
            seen.add(name)
            if len(sequence) != len(found[0][1]):
                raise JobError(
                    f"the sequences are not aligned: {shown} has {len(sequence)} positions and"
                    f" the first has {len(found[0][1])}"
                )
            if wrong := set(sequence.upper()) - set(letters):
                raise JobError(f"{shown} contains {min(wrong)!r}, which is not allowed here")
        self.length = len(found[0][1])
        if not self.length:
            raise JobError("the sequences are empty")
        self.rows = [(f"S{n:06}", sequence) for n, (_, sequence) in enumerate(found, 1)]
        self.names = {f"S{n:06}": name for n, (name, _) in enumerate(found, 1)}

    def write_fasta(self, path):
        path.write_text("".join(f">{name}\n{letters}\n" for name, letters in self.rows))

    def _restore(self, source, target, form):
        # Line by line: the samples of a long MrBayes run take hundreds of megabytes.
        with (
            source.open(encoding="utf-8", errors="replace", newline="") as lines,
            target.open("w", encoding="utf-8", newline="") as restored,
        ):
            for line in lines:
                restored.write(
                    _STAND_IN.sub(lambda match: form(self.names.get(match[0], match[0])), line)
                )

    def restore_tree(self, source, target):
        """Copy a Newick or Nexus file, with the real names quoted where they need to be."""
        self._restore(source, target, quoted)

    def restore_text(self, source, target):
        """Copy a report meant for reading."""
        self._restore(source, target, str)


def quoted(name):
    return name if _PLAIN.fullmatch(name) else "'" + name.replace("'", "''") + "'"


DNA = "ACGTURYSWKMBDHVN?-.OX"
PROTEIN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ?-.*"
