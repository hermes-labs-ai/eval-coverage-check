"""Build the public source bundle from an explicit allowlist; no task state included."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
FILES = ("LICENSE", "README.md", "coverage.mjs", "inspect-json.mjs", "pair.mjs", "review.mjs", "check-pair.mjs", "pair.test.mjs", "check-coverage.mjs", "check-inspect.mjs", "coverage.test.mjs", "smoke-demo.mjs", "make-native-fixture.py", "ci-example.yml", "index.html", "app.mjs", "style.css", "build-bundle.py")
with zipfile.ZipFile(ROOT / "eval-coverage-check.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
    for name in FILES:
        info = zipfile.ZipInfo("eval-coverage-check/" + name, date_time=(2026, 12, 9, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        archive.writestr(info, (ROOT / name).read_bytes())
print(f"Built eval-coverage-check.zip from {len(FILES)} allowlisted public files")
