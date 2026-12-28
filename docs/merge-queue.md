# The merge queue

In a repository with a merge queue, a pull request with green checks isn't merged at once.
**Merge when ready** (or `gh pr merge`) puts it into the queue. If its checks aren't green
yet, it goes in as soon as they are. GitHub then puts it on top of main and of the pull
requests ahead of it, and runs the required checks on the result. If they are green, that
very commit becomes main. Not every LedFx repository has a queue: without one, a pull
request has no **Merge when ready** and is merged as usual.

- You don't have to update your branch when main moves on. The queue tests it with the
  newest main.
- If a check fails, the pull request leaves the queue and says why on its page, unless a
  later entry that is green [takes it along](#if-you-write-a-workflow). Mend it, or put it
  back if the failure had nothing to do with it.
- GitHub refuses a push to a branch in the queue. Choose **Remove from queue** on the pull
  request first.
- Release pull requests go through the queue too, and so do the updates that Renovate
  merges by itself.
- In an emergency, an admin can go past the queue on a pull request (**Merge without
  waiting for requirements to be met**, or `gh pr merge --admin`). Then nothing has tested
  it together with what is on main.

## What runs where

GitHub's runners are few, so each step runs only what it has to:

- **The pull request** is the full test of the change. LedFx's own leave some Python
  versions and macOS to a nightly run.
- **The queue** runs what two changes can break together, although each was green by
  itself. It runs that on Linux and Windows, and never on macOS, whose runners are the
  scarcest.
- **Main** runs only what the queue left out, and in some repositories that is nothing.
  In [home-assistant-integration](https://github.com/LedFx/home-assistant-integration) and
  [home-assistant-app](https://github.com/LedFx/home-assistant-app), a release writes its
  new version straight to main, past the queue, so a push to main runs their checks.
- **A release's tag** runs everything, in LedFx and its libraries.

## If you write a workflow

- **Answer `merge_group` with every required check.** The queue waits for each of them. One
  that never reports holds its entry until the queue's timeout, and then the pull request
  leaves the queue.
- **To find what changed, compare with main** (`main...HEAD`), never with
  `github.event.merge_group.base_sha`. That is the entry ahead in the queue, not main. When
  the last entry of a group is green, all those ahead merge with it, even one that failed.
  So each run has to test everything between main and its own commit. Compared with
  `base_sha`, it sees only its own pull request, and can skip the test that the one ahead
  breaks.
- **Give no job a secret, a token of an app, or permission to write** on `merge_group`. The
  queue's branch holds contributors' code. The workflow's own read-only token is fine.
- **Keep the queue's jobs few, and none near its own time limit.** The queue waits only so
  long for the checks ([how long](repository-settings.md#the-standard-and-why)), and the
  wait for runners is part of that.
