# mycohome-apps

The programs that mycohome volunteers run, and how their container images are built. mycohome is a
volunteer computing project for mycology.

| Folder | What it does |
|---|---|
| `bench` | A small fixed amount of work with a known answer, for measuring how fast a computer is |
| `harness` | The small program that starts inside every image. It receives one job, runs it and leaves |

Images are built only by the [publish workflow](.github/workflows/publish.yml) in this repository, so
that anyone can see what is in them. They are listed at
`ghcr.io/alanrockefeller/mycohome-APP:RELEASE`.

Being published here does not make an image run anywhere. Volunteers' computers run only images named
by their exact digest in a catalog signed by the project, without network access, as an unprivileged
user, and with a read-only file system.

To build one yourself, from this folder:

    podman build -f bench/Containerfile .
