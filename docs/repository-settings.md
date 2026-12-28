# Settings of the repositories that publish to PyPI

LedFx, its libraries and [release-ci](https://github.com/LedFx/release-ci), whose code
publishes them, are set the same way. The values are in
[`settings/pypi-repositories.json`](../settings/pypi-repositories.json), and
[`tools/repo_settings.py`](../tools/repo_settings.py) compares GitHub with them:

```bash
python3 tools/repo_settings.py                            # what differs
python3 tools/repo_settings.py --apply samplerate-ledfx   # set one right
mise run test                                             # the tests of this repository
```

**Before you use `--apply`:** the workflows behind the required checks must run on
`merge_group`. `--apply` turns on the [merge queue](merge-queue.md), and a check that doesn't
answer the queue stops every merge: each pull request waits there for 120 minutes and then
drops out.

It needs `gh`, logged in as an admin of the organization. It deletes nothing: what
the standard doesn't know (another ruleset, an old PyPI token) is only reported.
Change a setting in the file first, by pull request, and then apply it. A change made
by hand on GitHub shows up as a difference the next time.

## The standard, and why

| Setting | Value | Why |
| --- | --- | --- |
| Merging | Squash only, with the pull request's title as the commit | release-please makes the version and the changelog from these titles |
| Required checks | `CI passed` and `Conventional PR title` | `CI passed` waits for every job that the change needs, so jobs can be renamed or added without a change here |
| Approving reviews | None required | There are few maintainers, nobody can approve their own pull request, and dependency updates merge themselves once CI is green |
| Open review threads | Must be resolved | A finding gets an answer before the merge |
| Merge queue | Squash. Up to two entries are tested at once, and up to ten merge together, without waiting for more. Only the last one's checks must be green (`HEADGREEN`) | A pull request is tested on top of what merges before it, so nobody has to update a branch by hand. Few tests at once, because runners are few. See [the merge queue](merge-queue.md) |
| Time for the checks of a queue entry | 120 minutes | GitHub's Linux runners have taken over 50 minutes to come, and that wait counts too |
| Who can go around the rules of `main` | Admins, only through a pull request | Nobody pushes to `main` directly |
| Branches | Deleted after the merge | |
| Release tags `v*` | Made only by admins and the ledfx-automation app. Nobody else can move or delete one | A tag starts a release |
| Environment `pypi` | Only for tags `v*`, and a maintainer approves each run | Nothing reaches PyPI without a person's yes |
| Releases | Immutable | The files and the tag of a release stay what they were |
| Token of the workflows | Read only | Each job asks for what it needs |
| Runs for people from outside | Wait for approval | Their code runs only after somebody has read it |
| Secret scanning, push protection | On | |
| Code scanning (CodeQL) | On, GitHub's default setup | It looks for faults in the code and in the workflows, and needs no workflow of its own. It is not a required check, so read what it finds under Security |
| Dependabot alerts | On | Renovate reads them for security updates |
| Dependabot security updates | Off | Renovate opens them already, and two pull requests for one update get in each other's way |
| Private vulnerability reports | On | See the [security policy](../SECURITY.md) |
| Wiki | Off | The docs are in the repository |

## Publishing to PyPI

- PyPI trusts the workflow itself ([Trusted Publishing](https://docs.pypi.org/trusted-publishers/)).
  No repository needs a PyPI token.
- PyPI knows a publisher by repository, workflow file and environment. So the names
  below stay as they are, although they differ: whoever renames one has to register
  it on PyPI first.
- The steps of the publishing job come from [release-ci](https://github.com/LedFx/release-ci).

| Repository | On PyPI | Workflow | Environment |
| --- | --- | --- | --- |
| [LedFx](https://github.com/LedFx/LedFx) | `ledfx` | `ci.yml` | `production` |
| [aubio-ledfx](https://github.com/LedFx/aubio-ledfx) | `aubio-ledfx` | `build.yml` | `pypi` |
| [audio-hotplug](https://github.com/LedFx/audio-hotplug) | `audio-hotplug` | `publish.yml` | `pypi` |
| [ledfx-senders](https://github.com/LedFx/ledfx-senders) | `ledfx-senders` | `ci.yml` | `pypi` |
| [pyfastnoiselite-ledfx](https://github.com/LedFx/pyfastnoiselite-ledfx) | `pyfastnoiselite-ledfx` | `build.yml` | `pypi` |
| [samplerate-ledfx](https://github.com/LedFx/samplerate-ledfx) | `samplerate-ledfx` | `ci.yml` | `pypi` |

## Where LedFx itself differs

- Its rulesets, the merge queue's among them, are its own, and the tool leaves them alone.
- The text of the pull request goes into the commit.
- It keeps its wiki.

## Where release-ci differs

It publishes nothing to PyPI, so it has no environment. Its tags are still protected:
they name the code that runs when a library is published.

## A new library

1. Name it `NAME-ledfx` if it is a fork, keep the name for `import`, and say at the top
   of the README why the fork exists and who made the original.
2. Support the Python versions that LedFx supports, from 3.11 on.
3. Take `release-please.yml`, `pr-title.yml`, `autofix.yml` and `runner-retry.yml` from
   [samplerate-ledfx](https://github.com/LedFx/samplerate-ledfx/tree/main/.github/workflows),
   extend [renovate-config](https://github.com/LedFx/renovate-config), and have one job
   called `CI passed`.
4. Take the shared checks with an `hk.pkl`, and add what they need to `mise.toml`:
   hk, uv, yq, taplo, actionlint, shellcheck and zizmor. See
   [Checks](../README.md#checks). Give zizmor its token and the weekly run, as
   [Workflows](../README.md#workflows) shows.
5. Make sure that the workflows behind `CI passed` and `Conventional PR title` run on
   `merge_group`, as [the merge queue](merge-queue.md#if-you-write-a-workflow) says. They
   must be on `main` before the next step, or nothing can merge.
6. Add the repository to the settings file, and run the tool with `--apply`.
7. Register the Trusted Publisher on PyPI, before the first release.
8. Add it to the tables here and in [how LedFx works](how-ledfx-works.md).
