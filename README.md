# LedFx's .github repository

What the repositories of the LedFx organization share.

| | |
| --- | --- |
| [How LedFx works](docs/how-ledfx-works.md) | Which repository does what, and how a change gets to a release |
| [Repository settings](docs/repository-settings.md) | How the repositories that publish to PyPI are set, why, and the tool that checks it |
| [The merge queue](docs/merge-queue.md) | How a pull request gets into main, and what a workflow needs for it |
| [Checks](#checks) | The checks that run in CI, and before a commit if you want |
| [Security policy](SECURITY.md) | For each repository without one of its own |
| [`profile/README.md`](profile/README.md) | The text on [the organization's page](https://github.com/LedFx) |

## Checks

[`hk/base.pkl`](hk/base.pkl) holds the checks that the repositories share, for
[hk](https://hk.jdx.dev) 2.17.0 or newer. A repository takes them with an `hk.pkl`
that names a commit of this repository:

```pkl
amends "hk:/git/github.com/LedFx/.github@<commit sha>/hk/base.pkl"
```

That gives it `hk check` and `hk fix`. To have git check each commit in your clone as
well, run `mise exec -- hk install --mise` there once. That check never changes a file by
itself. hk fetches the commit once and then works offline. Renovate offers newer commits.

| Step | What it runs | What the repository needs |
| --- | --- | --- |
| `trailing-whitespace`, `newlines` | hk itself | |
| `merge-conflict`, `yaml`, `json` | [yq](https://github.com/mikefarah/yq) | `yq` in `mise.toml` |
| `toml` | [taplo](https://taplo.tamasfe.dev) | `taplo` in `mise.toml` |
| `ruff-check`, `ruff-format` | [ruff](https://docs.astral.sh/ruff/) from `uv.lock` | `uv` in `mise.toml`, and `ruff` in the group `dev` |
| `arbitre` | [arbitre](https://github.com/jdx/arbitre), with shellcheck | `github:jdx/arbitre` and `shellcheck` in `mise.toml`, `.github/arbitre.yaml`, and what [Workflows](#workflows) says |

[`mise.toml`](mise.toml) here is an example with all of them. `skip_steps` drops a
step, and naming a step changes it or adds one:

```pkl
amends "hk:/git/github.com/LedFx/.github@<commit sha>/hk/base.pkl"

exclude = List("external/patches/**")
skip_steps = List("newlines")

steps {
  ["ruff-format"] {
    types = List("python", "markdown")
  }
}
```

`merge-conflict` refuses a line that is `<<<<<<<` or `>>>>>>>`, alone or with a name
after it, and `|||||||` with a name. It lets `=======` pass, which also underlines a
heading. A patch that adds such lines passes, because they start with a `+` there. Indent
a conflict that a document shows, or leave the file out:

```pkl
steps {
  ["merge-conflict"] {
    exclude = List("docs/conflicts.md")
  }
}
```

To change this repository, install [mise](https://mise.jdx.dev). `mise run setup` runs
`hk install --mise` here, and `mise run check` and `mise run test` run everything. hk has
no build for Intel Macs: there, leave the checks to CI.

### Workflows

LedFx runs on people's computers, and workflows build and publish it. So any finding of
arbitre fails the check, of whatever severity, and so does a file that it can't read. It
took the place of actionlint, whose author has given it up, and of zizmor, whose checks it
has too. Its `# zizmor: ignore[…]` comments still count. It doesn't read
`.pre-commit-config.yaml`, as zizmor did.

arbitre can also ask GitHub whether an action has a known fault, and whether a commit is
the version that the comment beside it names. For that it needs a token. Give it to the
step that runs the checks, and run the workflow once a week too, because a fault can
become known without a commit. In a repository with a
[merge queue](docs/merge-queue.md) the workflow answers the queue too. The queue tests
the commit that becomes main, so this one doesn't run again on the push to main. A
repository without a queue keeps `push: branches: [main]`:

```yaml
on:
  pull_request:
  merge_group:
  schedule:
    - cron: "17 4 * * 1"

permissions:
  contents: read

# and in the job, after the checkout and mise:
      - run: mise run check
        env:
          ARBITRE_ONLINE: strict
          GITHUB_TOKEN: ${{ github.token }} # it may only read
```

Without `ARBITRE_ONLINE` it leaves those questions out and still passes, so look for it
when you review a workflow that runs the checks. `strict` fails when GitHub gives no
answer. GitHub stops the weekly run of a
repository in which nothing has happened for 60 days.

- Name an action's whole version beside its commit: `# v7.0.1`, not `# v7`. `v7` moves on
  to the next version, and then the check fails.
- If a finding is wrong or can't be mended, except one rule for one file in
  `.github/arbitre.yaml`, with the reason. A caller of the
  [auto-fix](#auto-fix-autofixci) needs this one:

  ```yaml
  ignores:
    - rule: ref-version-mismatch
      file: .github/workflows/autofix.yml
      reason: it names a commit of LedFx/.github's main, which moves on
  ```

## Auto-fix (autofix.ci)

`.github/workflows/autofix.yml` runs a repository's own checks and lets
[autofix.ci](https://autofix.ci) commit the fixes to the pull request. It uses hk
where there is an `hk.pkl` ([Checks](#checks)), and otherwise
[prek](https://github.com/j178/prek) with the repository's `.pre-commit-config.yaml`.
To opt a repository in, install the autofix.ci app on it and add
`.github/workflows/autofix.yml`:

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

Run the same checks locally with `mise run fix`, or `prek run --all-files` where
there is no `hk.pkl`.

autofix.ci never commits changes under `.github/`. If a check wants to change a
file there, the whole fix is refused: fix it locally instead.

## Contributing

- We welcome and embrace all, however we believe that all people should feel safe and be protected within our community. As such, you agree to our [Code of Conduct](https://github.com/LedFx/LedFx/blob/master/CODE_OF_CONDUCT.md) when contributing to our project.
