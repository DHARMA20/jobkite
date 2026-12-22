import sys

if ("pytest" in sys.modules or any(a.startswith("tests.test_") for a in sys.orig_argv)) and "--live" not in sys.argv:
    from tests import sample

    sample.use()
