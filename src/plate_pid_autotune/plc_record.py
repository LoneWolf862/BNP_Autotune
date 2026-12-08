"""Read-only PC-timed acquisition for commissioning with the existing logic."""
import csv
from datetime import datetime, timezone
import math
from pathlib import Path
import time

from .plc_trial import capture_directory, identity, write_metadata

FIELDS = ("x_setpoint", "x_position", "y_setpoint", "y_position")


def record(plc, tags, output, duration, period, unit=None, revision=None):
    if not all(math.isfinite(v) and v > 0 for v in (duration, period)):
        raise ValueError("Duration and polling period must be finite and positive")
    if period > duration or len(tags) != 4 or len({t.casefold() for t in tags}) != 4:
        raise ValueError("Use four distinct tags and a polling period no longer than the recording")
    metadata = dict(trial_id=Path(output).name, source="experimental", active_axis="x",
                    controller=identity(plc), controller_revision=revision, position_unit=unit,
                    started_utc=datetime.now(timezone.utc).isoformat(), acquisition="host_poll",
                    time_source="PC monotonic clock, midpoint of grouped tag read",
                    nominal_sample_period_s=period, requested_duration_s=duration,
                    tags=dict(zip(FIELDS, tags)), trial_outcome="recorded")
    count = 0
    failure = None
    with capture_directory(output) as folder:
        with (folder / "trial.csv").open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(("time_s", *FIELDS, "read_start_s", "read_end_s"))
            start = time.monotonic()
            next_read = 0.0
            try:
                while next_read < duration:
                    delay = next_read - (time.monotonic() - start)
                    if delay > 0:
                        time.sleep(delay)
                    before = time.monotonic() - start
                    if before >= duration:
                        break
                    replies = plc.read(*tags)
                    after = time.monotonic() - start
                    values = []
                    for tag, reply in zip(tags, replies, strict=True):
                        if reply.error is not None:
                            raise ValueError(f"Read {tag}: {reply.error}")
                        value = reply.value
                        if type(value) not in (int, float) or not math.isfinite(value):
                            raise ValueError(f"Expected a finite numeric observation from {tag}")
                        values.append(value)
                    writer.writerow(((before + after) / 2, *values, before, after))
                    count += 1
                    # Skip missed slots. Never issue a burst of catch-up reads.
                    next_read = (math.floor(after / period) + 1) * period
            except (Exception, KeyboardInterrupt) as exc:
                # Archive the valid prefix even if transport breaks or the operator stops.
                metadata.update(trial_outcome="interrupted", acquisition_error=str(exc) or type(exc).__name__)
                failure = exc
        write_metadata(folder, {**metadata, "sample_count": count})
    if failure is not None:
        raise failure
    return count
