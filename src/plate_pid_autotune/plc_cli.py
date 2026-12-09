"""Commission one named Logix controller and acquire supervised plate trials."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .pattern import record_pattern
from .plc_record import record
from .plc_trial import fetch, identity, status, step

CANDIDATE_TAGS = ("X_ref", "X_pos", "Y_ref", "Y_pos", "X_kp", "X_kd", "Y_kp", "Y_kd")


def probe(plc, names):
    """Report each tag individually so one bad mapping doesn't hide good reads."""
    replies = plc.read(*names)
    if len(names) == 1:
        replies = [replies]
    if len(replies) != len(names):
        raise ValueError("Incomplete tag read response")
    print(json.dumps(identity(plc), indent=2))
    for name, reply in zip(names, replies):
        if reply.error is None:
            print(f"{name} [{reply.type}] = {reply.value}")
        else:
            print(f"{name}: {reply.error}", file=sys.stderr)
    return int(any(reply.error is not None for reply in replies))


def verify_scratch(plc, value):
    tag = "BNP_CommsTest"
    if not -(2**31) <= value < 2**31:
        raise ValueError("Test value must fit a signed DINT")
    before = plc.read(tag)
    if before.error is not None or before.type != "DINT":
        raise ValueError(f"Expected a standalone {tag} DINT: {before.error or before.type}")
    if before.value == value:
        raise ValueError(f"{tag} is already {value}. Choose a different test value.")
    reply = plc.write(tag, value)
    if reply.error is not None:
        raise ValueError(f"Write {tag}: {reply.error}")
    after = plc.read(tag)
    if after.error is not None or after.value != value:
        raise ValueError(f"Could not verify {tag}: {after.error or after.value}")
    print(f"Verified {tag} changed from {before.value} to {value}.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", required=True, help="Verified PLC IP or Logix route, e.g. IP/slot")
    commands = parser.add_subparsers(dest="command", required=True)
    probe_parser = commands.add_parser("probe", help="Read controller identity and selected tags")
    probe_parser.add_argument("tags", nargs="*", help="Defaults to the eight screenshot tag names")
    scratch = commands.add_parser("test-write", help="Write and read back the unused BNP_CommsTest DINT")
    scratch.add_argument("value", type=int, help="New integer value to leave in the scratch tag")
    rec = commands.add_parser("record", help="Read both axes while a step is commanded locally")
    rec.add_argument("--tags", nargs=4, metavar=("X_REF", "X_POS", "Y_REF", "Y_POS"),
                     default=CANDIDATE_TAGS[:4])
    rec.add_argument("--duration", type=float, required=True, help="Recording duration in seconds")
    rec.add_argument("--period", type=float, required=True, help="Requested PC polling interval in seconds")
    pattern = commands.add_parser("pattern-record", help="Observe the V0.2 SW_6 pattern, tuning and permits")
    pattern.add_argument("--duration", type=float, default=90, help="Seconds of observation (default 90)")
    pattern.add_argument("--period", type=float, default=.05, help="PC polling period in seconds (default .05)")
    pattern.add_argument("--legs", type=int, help="Finish early after this many X legs exit to the next Y target")
    pattern.add_argument("--command-traces", action="store_true", help="Include each axis's requested and limited commands and its high/low settings")
    commands.add_parser("status", help="Read the BNP trial interface state and local arm ID")
    run = commands.add_parser("step", help="Submit one X step to a locally armed PLC")
    run.add_argument("--arm-id", type=int, required=True)
    run.add_argument("--target-x", type=float, required=True, help="Absolute target in PLC position units")
    run.add_argument("--tuning", type=float, nargs=4, metavar=("KP", "KD", "PRE", "POST"),
                     help="Apply these four X settings before the baseline period")
    get = commands.add_parser("fetch", help="Retrieve one completed or aborted PLC recording")
    get.add_argument("--arm-id", type=int, required=True)
    for cmd in (get, rec, pattern):
        cmd.add_argument("--out", type=Path, required=True, help="New raw trial directory")
        cmd.add_argument("--unit", help="Verified position unit shared by both axes")
        cmd.add_argument("--project-revision", help="Identifier for the running Studio project")
    args = parser.parse_args(argv)
    try:
        from pycomm3 import LogixDriver
        from pycomm3.exceptions import PycommError
    except ImportError:
        print('Install the PLC driver with python -m pip install -e ".[plc]"', file=sys.stderr)
        return 1
    try:
        with LogixDriver(args.path) as plc:
            if args.command == "probe":
                return probe(plc, args.tags or CANDIDATE_TAGS)
            if args.command == "test-write":
                verify_scratch(plc, args.value)
            elif args.command == "pattern-record":
                count = record_pattern(plc, args.out, args.duration, args.period, args.unit,
                                       args.project_revision, args.legs, args.command_traces)
                print(f"Saved {count} PC-timed SW_6 pattern observations to {args.out}")
            elif args.command == "record":
                count = record(plc, args.tags, args.out, args.duration, args.period,
                               args.unit, args.project_revision)
                print(f"Saved {count} PC-timed observations to {args.out}")
            elif args.command == "status":
                arm_id, state, fault = status(plc)
                print(f"ID {arm_id}, state {state}, fault {fault}")
            elif args.command == "step":
                state = step(plc, args.arm_id, args.target_x, args.tuning)
                print(f"PLC acknowledged trial {args.arm_id}: {state}")
            else:
                state, count = fetch(plc, args.arm_id, args.out, args.unit, args.project_revision)
                print(f"Saved {count} samples from {state} trial {args.arm_id} to {args.out}")
            return 0
    except (OSError, PycommError, ValueError) as exc:
        print(f"PLC error: {exc}", file=sys.stderr)
        if args.command == "step":
            print("Check status and the local controls before sending any further request.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
