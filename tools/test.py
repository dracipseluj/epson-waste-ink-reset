"""Run offline tests. Provide the path to the pinned wheel as the sole argument."""
import hashlib
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHA = "dc2ab3743c7ac8bd067a2757d172804b989a9772104d1c345ae98404f1946f9b"


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -I -S -B tools/test.py path/to/epson_usb-0.1.2-py3-none-any.whl")
    wheel = Path(sys.argv[1]).resolve(strict=True)
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != SHA:
        raise SystemExit("Unexpected epson-usb wheel")
    os.environ["EPSON_TEST_WHEEL"] = str(wheel)
    sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(wheel)]
    import entretien
    if entretien.WHEEL != SHA:
        raise SystemExit("Pinned dependency differs between runtime and tests")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return int(not result.wasSuccessful() or not result.testsRun)


if __name__ == "__main__":
    sys.exit(main())
