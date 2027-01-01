# Reproduce the checks

Use Python 3.12 in a fresh virtual environment and Node 22+. The base package has no runtime dependencies.

```sh
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
python -m pip install dist/*.whl
python -m unittest discover -s tests
node --test browser/*.test.mjs
node browser/smoke-demo.mjs
python -m pip install 'inspect-ai==0.3.299' 'hermes-rubric[inspect]==1.3.1'
python -m unittest discover -s tests
python examples/inspect_demo.py demo --verify
```

For an accounting change add a minimal synthetic case to the differential suite. Check the whole receipt, including cases held or rejected. New producer support needs an independently planned roster and a reproducible export from a named release. To support another Inspect AI release, add it to both readers, `browser/make-native-fixture.py` and the CI loop over real logs, then run `tests/test_inspect.py` with that release installed. Avoid real user data.

Update both checker versions and regenerate examples/receipt.json on version changes. Run `python browser/build-bundle.py` after changing browser files. Test the ZIP over localhost as described in [browser/README.md](browser/README.md). Keep this repository authoritative. Update the company site's `scripts/sync-eval-coverage.py` digest from the reviewed release ZIP and run it with `--sync PATH_TO_ZIP`. Verify both published downloads against the release hash.

Publish the reviewed release commit's `browser/` tree as the root of the project's
`gh-pages` deployment branch. Preserve earlier deployments in its history.
Check that the public `#pair=` example runs, an edit produces a working new
review link and the ZIP matches that commit before publishing the package.
Then push the tag `vX.Y.Z` on the same commit. The tag starts
[publish.yml](.github/workflows/publish.yml), which builds, tests and uploads the
package to PyPI with trusted publishing. Attach the files from PyPI to the
GitHub release.
The company site is a separate mirror. Keep its existing approvals intact.
