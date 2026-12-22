"""Run every Experiment A step in order for one profile.

    python -m iotguard.offline.pipeline --profile smoke
    python -m iotguard.offline.pipeline --profile final --from split   # resume from a step

Each step can also be run on its own: python -m iotguard.offline.<step> --profile <p>
(acquire is separate: python -m iotguard.offline.acquire)
"""

from __future__ import annotations

import argparse
import sys
import time

from iotguard.offline import audit, dedup, figures, prepare, split, train_eval

STEPS = [("prepare", prepare), ("dedup", dedup), ("split", split), ("audit", audit),
         ("train_eval", train_eval), ("figures", figures)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    ap.add_argument("--profile", required=True)
    ap.add_argument("--from", dest="start", default="prepare", choices=[s for s, _ in STEPS])
    args = ap.parse_args(argv)
    names = [s for s, _ in STEPS]
    for name, mod in STEPS[names.index(args.start):]:
        t0 = time.perf_counter()
        print(f"===== {name} =====", flush=True)
        rc = mod.main(["--config", args.config, "--profile", args.profile])
        if rc:
            return rc
        print(f"===== {name} done in {time.perf_counter() - t0:.1f}s =====", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
