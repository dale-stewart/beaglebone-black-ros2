# Mutation testing pilot: do the tests catch a broken build?

*Run 2026-12-02 on Yocto 6.0.4 (Wrynose), meta-ros `b24cf940a7`, ROS 2 Lyrical,
`MACHINE = beaglebone-yocto`.*

## Summary

Passing tests show a build works. They don't show the tests would notice
if it broke. To check that, I made seven deliberate breaks ("mutants") in
this repo's build configuration and ran the tests against each one.

- The tests caught **4 of the 5** mutants that changed the build, each with
  the test predicted to catch it.
- **1 survived**: removing `python-cmake-module` from the SDK broke no test.
  It turned out nothing in this project uses it, so it's recorded as a
  known gap rather than a missing test.
- **2 were equivalent**: removing `pluginlib` or `ament-lint-common` from
  the SDK list left the SDK unchanged, because other packages pull them in.

The work-arounds for meta-ros
[#1205](https://github.com/ros/meta-ros/issues/1205) and
[#1920](https://github.com/ros/meta-ros/issues/1920) that the tests were
written for are all guarded: removing any of them fails a test.

## Why mutation testing

Code coverage measures what the tests *ran*, not what they *checked*. A
mutant is a small, deliberate break. If some test fails, the suite
**killed** it; if every test passes, it **survived**, and that's a concrete
example of behavior that could change without anyone noticing.

Most of what this repo does lives in bitbake configuration, not code, so
the mutants here are configuration changes: a package removed from the
SDK, a class disabled, a CMake argument dropped.

## Method

[`tools/mutate`](../tools/mutate) runs the mutants in
[`mutants/config.yml`](../mutants/config.yml):

1. **Baseline.** Build the SDK and run the tests unmutated. All must pass
   (SDK tests 7/7, `oe-selftest` 2/2), or a failure under a mutant means
   nothing.
2. **Each mutant**, one at a time:
   1. Apply it as a kas overlay (`local.conf` lines), so no source file is
      edited.
   2. Rebuild what it affects. sstate makes this a few minutes.
   3. If the SDK manifests are identical to the baseline's, mark it
      **equivalent** and skip the tests.
   4. Otherwise run the test stages it names, and compare the result with
      the test it was predicted to fail.
3. Restore the unmutated SDK.

Writing down a prediction for each mutant before running it matters: a
mutant that's caught, but by a different test than expected, or not
caught at all, shows a gap in understanding as well as in the tests.

## Results

| Mutant | What it breaks | Outcome | Caught by |
|---|---|---|---|
| `no-ros-sdk-env` | Sourcing the SDK no longer sets up ROS (#1920) | killed, as predicted | 6 of the 7 SDK tests; only the `ament_python` build, which needs no CMake, passes |
| `no-ament-cmake-ros-core` | Every `rclcpp` package fails to configure in the SDK (#1920) | killed, as predicted | the 3 CMake build tests, and the NumPy canary (it failed with a different error); the environment tests still pass |
| `no-python-cmake-module` | Packages using `python_cmake_module` won't configure in the SDK | **survived** (predicted to be caught) | none |
| `no-pluginlib` | Plugin packages may not build in the SDK | equivalent | not tested: SDK unchanged |
| `no-ament-lint-common` | `ament_lint_auto` packages may not configure | equivalent | not tested: SDK unchanged |
| `no-ros-cross-python` | ROS packages compile against the host's Python and NumPy headers (#1205) | killed, as predicted | `test_target_python_headers` |
| `cross-python-without-numpy` | Only the NumPy half of the #1205 fix removed | killed, as predicted | `test_target_python_headers` |

Each mutant took 2 to 3.5 minutes. The whole run, with the baseline and
the restore, took 24 minutes.

The pattern of failures is informative on its own. Without
`ament-cmake-ros-core`, the environment tests pass and every CMake build
test fails, which points straight at a missing CMake dependency rather than a
broken environment. That's the value of ordering tests from cheapest to
most expensive.

## Findings

**`python-cmake-module` isn't needed by anything in this project.** I
predicted the interface-package test would fail without it, as it would
have in earlier ROS releases. In Lyrical, the interface generators no
longer use it; only a few packages outside this image do, such as
`cv_bridge` and `stereo_image_proc`. It stays in the SDK list for anyone
building those, and the mutant is marked as a known gap (`expect: null`)
with that reason. A test for it would need a fixture for a dependency
nothing here has.

**Two SDK list entries do nothing in this image.** `pluginlib` and
`ament-lint-common` are in the SDK whether or not `bbb-ros-image.bb` lists
them. They stay listed, in case the image changes. This confirms what
[#1920](https://github.com/ros/meta-ros/issues/1920) already says: only
`nativesdk-ros-sdk-env` and `ament-cmake-ros-core` were needed, and the
other additions were copied from Jazzy's list without being tested one by
one. The pilot is that test.

**Every work-around has a test that guards it.** Removing either SDK
package from #1920, or either half of the #1205 class, fails a test. The
tests check what they claim to.

## Limits

- **Only the build configuration was mutated.** Mutants that change file
  contents (for example a wrong path in `/etc/ros/environment`) need a
  second kind of mutant, a patch applied in a separate worktree.
- **No runtime tests.** `./build.sh test-board` tests whatever is flashed on
  the board, not the mutant's image. Image mutants need QEMU
  (`MACHINE = qemuarm`), which can boot a fresh image for each mutant.
  Until then, mutants that only affect the image can't be judged.
- **Mutants model small breaks**, such as a missing package or a dropped
  argument. They don't find behavior nobody implemented.
- **Equivalence is per image.** An entry that's redundant here may matter
  for an image with different packages.

## Reproduce

```bash
./build.sh sdk                 # if the SDK isn't built yet
tools/mutate --list            # the mutants
tools/mutate                   # baseline, then every mutant
tools/mutate --only no-ros-cross-python
```

Logs and a `report.md` go to `build/mutate/`.

## Next steps

1. **Image mutants with QEMU runtime tests.** For example, remove
   `bbb-ros-env` from the image. It's predicted to survive: the runtime
   tests source `setup.sh` directly and never read `/etc/ros/environment`.
   That's a missing test.
2. **Patch mutants** for file contents and for the test fixtures themselves.
3. **Mutate before changing.** Before editing a recipe or class, run the
   mutants that touch it, so any change in behavior there is sure to fail
   a test.
