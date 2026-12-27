# LedFx's .github repository

What the repositories of the LedFx organization share.

| | |
| --- | --- |
| [How LedFx works](docs/how-ledfx-works.md) | Which repository does what, and how a change gets to a release |
| [Repository settings](docs/repository-settings.md) | How the repositories that publish to PyPI are set, why, and the tool that checks it |
| [Security policy](SECURITY.md) | For each repository without one of its own |
| [`profile/README.md`](profile/README.md) | The text on [the organization's page](https://github.com/LedFx) |

## Auto-fix (autofix.ci)

`.github/workflows/autofix.yml` runs a repository's own `.pre-commit-config.yaml`
with [prek](https://github.com/j178/prek) and lets [autofix.ci](https://autofix.ci)
commit the fixes to the pull request. To opt a repository in, install the
autofix.ci app on it and add `.github/workflows/autofix.yml`:

    name: autofix.ci # must be exactly this
    on:
      pull_request:
    permissions:
      contents: read
    concurrency:
      group: autofix-${{ github.ref }}
      cancel-in-progress: true
    jobs:
      autofix:
        uses: LedFx/.github/.github/workflows/autofix.yml@<commit sha> # main

Run the same hooks locally with `prek run --all-files` (or `prek install`).

autofix.ci never commits changes under `.github/`. If a hook wants to change a
file there, the whole fix is refused: fix it locally with prek instead.

## Contributing

- We welcome and embrace all, however we believe that all people should feel safe and be protected within our community. As such, you agree to our [Code of Conduct](https://github.com/LedFx/LedFx/blob/master/CODE_OF_CONDUCT.md) when contributing to our project.
