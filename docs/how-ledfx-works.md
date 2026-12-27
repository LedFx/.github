# How the LedFx organization works

For maintainers, and for anybody who wonders which repository does what.

## The repositories

| Repository | What it is |
| --- | --- |
| [LedFx](https://github.com/LedFx/LedFx) | The application: Python backend, web page, installers, Docker image |
| [home-assistant-app](https://github.com/LedFx/home-assistant-app) | LedFx as an app (add-on) of Home Assistant |
| [home-assistant-integration](https://github.com/LedFx/home-assistant-integration) | LedFx's lights, effects and scenes in Home Assistant |

Libraries that LedFx uses, each on PyPI:

| Repository | What it does | Ours or a fork |
| --- | --- | --- |
| [ledfx-senders](https://github.com/LedFx/ledfx-senders) | Sends frames to lights over the network, in Rust | Ours |
| [audio-hotplug](https://github.com/LedFx/audio-hotplug) | Notices when a sound device comes or goes | Ours |
| [aubio-ledfx](https://github.com/LedFx/aubio-ledfx) | Finds beats, notes and pitch in music | Fork of [aubio](https://github.com/aubio/aubio) |
| [samplerate-ledfx](https://github.com/LedFx/samplerate-ledfx) | Changes the sample rate of sound | Fork of [python-samplerate](https://github.com/tuxu/python-samplerate) |
| [pyfastnoiselite-ledfx](https://github.com/LedFx/pyfastnoiselite-ledfx) | Makes the noise that some effects draw | Fork of [PyFastNoiseLite](https://github.com/tizilogic/PyFastNoiseLite) |

A fork exists where the original has no release that LedFx can use. It keeps the
original's name for `import`, and its README says why it is there.

What the repositories share:

| Repository | What it does |
| --- | --- |
| [release-ci](https://github.com/LedFx/release-ci) | Publishes a tested release to PyPI and GitHub |
| [renovate-config](https://github.com/LedFx/renovate-config) | The rules for dependency updates |
| [.github](https://github.com/LedFx/.github) | This page, the [settings](repository-settings.md), the shared [checks](../README.md#checks) and autofix workflow, and the default security policy |
| [ledfx-tools](https://github.com/LedFx/ledfx-tools), [branding](https://github.com/LedFx/branding) | Tools around LedFx, and its logo and artwork |

## From a change to a release

1. **Pull request.** Its title is a [Conventional Commit](https://www.conventionalcommits.org),
   as `fix(devices): show every LED of a large WLED`. People read it in the changelog.
   `fix` and `perf` make a patch release, `feat` a minor one, and `!` marks a change that
   breaks something.
2. **Checks.** CI runs what the change can break, and the job `CI passed` says whether all
   of it went well. Repositories with an `hk.pkl` share their
   [checks](../README.md#checks). [autofix.ci](https://autofix.ci) corrects the formatting.
3. **Merge.** Squashed into one commit on `main`, once the checks are green and the review
   threads are resolved.
4. **Release pull request.** [release-please](https://github.com/googleapis/release-please)
   keeps one open with the next version and its changelog. Merging it is the decision to
   release: the ledfx-automation app then makes the tag `vX.Y.Z` and a draft release.
5. **Publishing.** The tag's CI run builds and tests everything again. Its last job waits
   until a maintainer approves it, and then uploads to PyPI, attests where the files come
   from, and publishes the release on GitHub.

If publishing stops halfway, run the failed jobs of that same run again. Don't move the
tag, and don't upload by hand.

## Dependencies

Renovate opens updates once a week, for versions that are at least 14 days old. Small
updates merge themselves when CI is green. Major versions, new versions of release-ci
and new commits of this repository wait for a person. Security updates come at once. The
details are in [renovate-config](https://github.com/LedFx/renovate-config).

## Security

Problems are reported privately, as the [security policy](../SECURITY.md) says, and fixed
in the private fork that GitHub makes for an advisory.
