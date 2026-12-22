"""Start JobKite: python main.py -> http://localhost:8000  (--demo: sample data, --doctor: diagnostics)"""
import sys

if "--demo" in sys.argv:   # sample jobs in a temporary folder; before the server is imported, so nothing of yours is opened
    from jobkite import demo

    demo.prepare()

from jobkite.server import app, run  # noqa: F401  (app: for `uvicorn main:app`)

if __name__ == "__main__":
    if "--doctor" in sys.argv:
        from jobkite.core import doctor

        rep = doctor.run_checks(include_network="--network" in sys.argv)
        print(doctor.format_report(rep))
        sys.exit(0 if rep.get("ok") else 1)
    run()
