# While the image is built: checks mb-mpi against mb. Under MPI, process number P adds P + 1 to the
# seed, so one process with seed 700 must write the same files as the ordinary program with 701.
set -euo pipefail
export PATH=/opt/mrbayes/bin:$PATH
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
awk -f /src/mrbayes/alan/selftest-data.awk >"$work/data.nex"
analysis() { # <folder> <seed> <command ...>
  mkdir "$work/$1"
  {
    cat "$work/data.nex"
    echo "begin mrbayes; set autoclose=yes nowarn=yes; set seed=5 swapseed=5; lset nst=6 rates=invgamma;"
    echo "set seed=$2 swapseed=9; mcmc ngen=3000 nchains=4 nruns=2 samplefreq=20 printfreq=1000; sump; sumt; quit; end;"
  } >"$work/$1/run.nex"
  (cd "$work/$1" && "${@:3}" run.nex >printed.txt 2>&1) || { tail -20 "$work/$1/printed.txt"; exit 1; }
}
mpi() { mpiexec.hydra -launcher fork -n "$1" mb-mpi "$2"; }
analysis plain 701 mb
analysis one 700 mpi 1
analysis four 700 mpi 4
analysis again 700 mpi 4
same() { # <folder> <folder>
  for ending in run1.t run2.t run1.p run2.p mcmc con.tre pstat tstat vstat parts; do
    cmp <(grep -v '\[ID:\|\[seed:' "$work/$1/run.nex.$ending") <(grep -v '\[ID:\|\[seed:' "$work/$2/run.nex.$ending")
  done
}
same plain one
same four again
echo "mb-mpi: one process does the same as mb, and four do the same every time"
