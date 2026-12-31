# mycohome-apps

The programs that mycohome volunteers run, and how their container images are built. mycohome is a
volunteer computing project for mycology.

| Folder | What it does |
|---|---|
| `bench` | A small fixed amount of work with a known answer, for measuring how fast a computer is |
| `mafft` | Aligns sequences with [MAFFT](https://github.com/AlanRockefeller/mafft) 7.526-opt10 |
| `iqtree` | Maximum likelihood trees with [IQ-TREE](https://github.com/AlanRockefeller/iqtree3) 3.1.4-dikarya2 |
| `raxml` | Maximum likelihood trees with [RAxML-NG](https://github.com/amkozlov/raxml-ng) 2.0.3 and the two patches in that folder |
| `mrbayes` | Bayesian trees with [MrBayes](https://github.com/AlanRockefeller/MrBayes-Alan) 3.2.9-dikarya2 |
| `ngspeciesid` | Draft consensus sequences from nanopore reads with [NGSpeciesID](https://github.com/ksahlin/NGSpeciesID) 0.5.0 |
| `harness` | The small program that starts inside every image. It receives one job, runs it and leaves |

Images are built only by the [publish workflow](.github/workflows/publish.yml) in this repository, so
that anyone can see what is in them. They are listed at
`ghcr.io/alanrockefeller/mycohome-APP:RELEASE`.

Being published here does not make an image run anywhere. Volunteers' computers run only images named
by their exact digest in a catalog signed by the project, without network access, as an unprivileged
user, and with a read-only file system.

To build one yourself, from this folder:

    podman build -f bench/Containerfile .

The tree programs need a processor with AVX2 and FMA (most since 2013). The same input, parameters
and seed then give the same result on every computer. IQ-TREE does so only on one thread: with more,
its weakly supported branches can differ, as they do with another seed. MrBayes shares its chains
between as many processes as it gets processors, each with its own random numbers, so it repeats
itself only on the same number of them. The setting `threads` limits both programs.

## Licenses

The files here are under the [MIT license](LICENSE), except the patches in `raxml`, which are under
the GNU Affero General Public License, version 3, like RAxML-NG itself. The programs inside the images keep
their own licenses, which are in `/licenses` in each image. Each `Containerfile` names the exact source it builds.
