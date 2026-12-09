"""Read-only PC-timed acquisition for commissioning with the existing logic."""
import csv
from datetime import datetime, timezone
import math
from pathlib import Path
import time

from .plc_trial import capture_directory, identity, write_metadata

FIELDS = ("x_setpoint", "x_position", "y_setpoint", "y_position")


def record(plc, tags, output, duration, period, unit=None, revision=None, *,
           fields=FIELDS, bool_fields=(), profile=None, stop_after_sample=None):
    if not all(math.isfinite(v) and v > 0 for v in (duration, period)):
        raise ValueError("Duration and polling period must be finite and positive")
    if period > duration or len(tags) != len(fields) or len({t.casefold() for t in tags}) != len(fields):
        raise ValueError("Use distinct tags for all fields and a polling period no longer than the recording")
    metadata = dict(trial_id=Path(output).name, source="experimental", active_axis="x",
                    controller=identity(plc), controller_revision=revision, position_unit=unit,
                    started_utc=datetime.now(timezone.utc).isoformat(), acquisition="host_poll",
                    time_source="PC monotonic clock, midpoint of grouped tag read",
                    nominal_sample_period_s=period, requested_duration_s=duration,
                    tags=dict(zip(fields, tags)), trial_outcome="recorded")
    if profile:
        metadata["capture_profile"] = profile
    count = 0
    failure = None
    with capture_directory(output) as folder:
        with (folder / "trial.csv").open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(("time_s", *fields, "read_start_s", "read_end_s"))
            start = time.perf_counter()
            slot = 0
            try:
                while slot * period < duration:
                    delay = slot * period - (time.perf_counter() - start)
                    if delay > 0:
                        time.sleep(delay)
                    before = time.perf_counter() - start
                    if before >= duration:
                        break
                    replies = plc.read(*tags)
                    after = time.perf_counter() - start
                    values = []
                    for field, tag, reply in zip(fields, tags, replies, strict=True):
                        if reply.error is not None:
                            raise ValueError(f"Read {tag}: {reply.error}")
                        value = reply.value
                        if field in bool_fields:
                            if type(value) is not bool:
                                raise ValueError(f"Expected a BOOL observation from {tag}")
                            value = int(value)
                        if type(value) not in (int, float) or not math.isfinite(value):
                            raise ValueError(f"Expected a finite numeric observation from {tag}")
                        values.append(value)
                    writer.writerow(((before + after) / 2, *values, before, after))
                    count += 1
                    if stop_after_sample and stop_after_sample(dict(zip(fields, values))):
                        metadata["end_reason"] = "requested reference sequence observed"
                        break
                    # Skip missed slots. Never issue a burst of catch-up reads.
                    slot = max(slot + 1, math.floor(after / period) + 1)
            except (Exception, KeyboardInterrupt) as exc:
                # Archive the valid prefix even if transport breaks or the operator stops.
                metadata.update(trial_outcome="interrupted", acquisition_error=str(exc) or type(exc).__name__)
                failure = exc
        write_metadata(folder, {**metadata, "sample_count": count})
    if failure is not None:
        raise failure
    return count
