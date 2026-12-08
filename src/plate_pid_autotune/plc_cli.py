"""Commission one named Logix controller and acquire supervised plate trials."""
from __future__ import annotations

import argparse
import json
import sys

CANDIDATE_TAGS = ("X_ref", "X_pos", "Y_ref", "Y_pos", "X_kp", "X_kd", "Y_kp", "Y_kd")


def probe(plc, names):
    """Report each tag individually so one bad mapping doesn't hide good reads."""
    replies = plc.read(*names)
    if len(names) == 1:
        replies = [replies]
    if len(replies) != len(names):
        raise ValueError("Incomplete tag read response")
    fields = ("product_name", "product_code", "revision", "serial", "name")
    print(json.dumps({k: plc.info.get(k) for k in fields}, indent=2))
    for name, reply in zip(names, replies):
        if reply.error is None:
            print(f"{name} [{reply.type}] = {reply.value}")
        else:
            print(f"{name}: {reply.error}", file=sys.stderr)
    return int(any(reply.error is not None for reply in replies))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", required=True, help="Verified PLC IP or Logix route, e.g. IP/slot")
    commands = parser.add_subparsers(dest="command", required=True)
    probe_parser = commands.add_parser("probe", help="Read controller identity and selected tags")
    probe_parser.add_argument("tags", nargs="*", help="Defaults to the eight screenshot tag names")
    args = parser.parse_args(argv)
    try:
        from pycomm3 import LogixDriver
        from pycomm3.exceptions import PycommError
    except ImportError:
        print('Install the PLC driver with python -m pip install -e ".[plc]"', file=sys.stderr)
        return 1
    try:
        with LogixDriver(args.path) as plc:
            return probe(plc, args.tags or CANDIDATE_TAGS)
    except (OSError, PycommError, ValueError) as exc:
        print(f"PLC error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
