# One supervised X step on the CompactLogix 5380

The Python client implements the following version 1 interface. The December 8, 2026 controller export for `test` (5069-L306ERM, firmware 38.011) contains the Hand and Auto logic and both PID routines. The trial tags below are additions. Implement and check the trial logic in Studio 5000 on the school workstation before using `step`. The read-only `probe` and `record` commands already work with the existing program tags.

## Tags to create in Studio 5000

All names below are controller scoped. Give Python Read/Write access only to `BNP_Request`. Set the other published tags to Read Only. Internal working tags and existing I/O stay under their existing owners.

| Tag | Logix type | Contents |
|---|---|---|
| `BNP_Request` | user-defined type `BNP_STEP_REQUEST` | In order: `ArmId DINT`, `ChangeTuning DINT`, then `TargetX REAL`, `Kp REAL`, `Kd REAL`, `PreFilter REAL`, `PostFilter REAL`. All members accessible. The PC writes the entire 28-byte structure in one request. |
| `BNP_Accepted` | same UDT | Frozen copy of the submitted values for this arm ID, including on a rejected matching request. |
| `BNP_Status` | `DINT[4]` | Interface version (=1), arm ID, state, application fault code. States: 0 idle, 1 armed, 2 running, 3 complete, 4 aborted. Fault 0 means clear. Publish all four together with CPS from a working array. |
| `BNP_Applied` | `REAL[8]` | Actual X Kp, Kd, pre-D filter setting, post-D filter setting, then the same four for Y. Latch from the active controller settings for the recorded interval. |
| `BNP_Count`, `BNP_PeriodUs` | `DINT` each | Actual number of valid rows, nominal recording interval in microseconds. |
| `BNP_TimeUs` | `DINT[N]` | Actual elapsed microseconds from the first capture. Use the controller clock, check monotonicity and range. |
| `BNP_XRef`, `BNP_XPos`, `BNP_YRef`, `BNP_YPos` | `REAL[N]` each | Reference used in that execution and corresponding feedback, in the same coordinate system on each axis. |

Choose the same concrete N for all five arrays. Allow two or more baseline samples and enough post-step time to observe settling and the desired hold. Arrays use 20 bytes per row in total. Check the controller's available memory. The client's transfer ceiling is 65,536 samples per trial.

## Where the changes go in the exported project

Open **Tasks → MainTask → MainProgram → Main**. This is the ladder main routine of a 1 ms periodic task. The numbers below are from the original export. Studio renumbers subsequent rungs when you insert a rung. The [routine whiteboard](controller/diagram.html#accept-x) shows the FBD arm latch and the Structured Text request receiver in scan order.

Use **Copy Trial_AcceptX** on the [Trial_AcceptX whiteboard](controller/diagram.html#body) for the complete baseline receiver. Its Controller Tags and MainProgram tables document each operand and its owner. Set the measured target limits and timer presets locally. The recorder supplies the current capture ID, committed count, baseline readiness and completion. Local rig logic supplies the permit, stability check, result release and recovery action.

```text
0–1  Derive HOA (Auto) and HandSelected from the panel inputs
2    Pause State_Matchine when HOA is false
     Restore saved pattern X once on re-entry to Auto, if a Hand trial took ownership
3    Execute State_Matchine when HOA is true
4    JSR State_Matchine
     JSR Trial_Command        update the local FBD arm latch
     JSR Trial_AcceptX        consume one matching request, then apply the X step at its edge
5    JSR Y_PID
6    JSR X_PID
     JSR Trial_Record         sample both references and positions after both PIDs
```

1. **Local arm.** `PB_Start` is a controller alias for `Local:1:I.Pt06.Data` with no references in the exported routines. Confirm its physical function and polarity at the panel. If suitable, require a release and fresh press in Hand with `SW_2` (X) and `SW_1` (Y) enabled. Holding Start across a mode change must not arm a trial. `PB_Stop` and `E_STOP` both alias `Local:1:I.Pt07.Data`. The operator reports the E-stop also removes servo power. The export shows the PLC input side of that circuit.
2. **Accept the baseline request.** Call `Trial_Command` every scan. Immediately afterward call `Trial_AcceptX` unconditionally so it can read the updated arm and process permit loss and timeouts. This Structured Text routine implements the arm ID, request snapshot, bounds and acknowledgement rules below. Initially accept only `ChangeTuning = 0`. Apply the validated X target to the existing **program-scoped** `X_ref` once at the recorded step edge. The zero gain fields in a baseline request are placeholders. Keep both axes' tuning and `Y_ref` at their existing values.
3. **Preserve Auto's X target.** Immediately before the first accepted Hand step that takes ownership, save the original `X_ref` in a program-local `SavedPatternX` (REAL) and set `PatternXRestorePending` (BOOL). Preserve that first snapshot through further Hand steps and Off. On return to Auto, restore it once before the existing `SFP(State_Matchine,Execute)` and clear the flag. For example, `Action_009` assigns only `Y_ref`. If Auto resumes there, it relies on the X target from the preceding pattern step. When handing back to an interrupted dwell, require the ball to requalify for the full dwell before advancing.
4. **Measure the step.** `Trial_Record` uses program-local `X_ref`, `X_pos`, `Y_ref`, and `Y_pos`. Record the actual X reference edge. Report both the time from that edge to entry into the qualifying interval and the time the dwell is confirmed. The pattern's entry tests use `ABS(X_Error) < 0.4` and `ABS(Y_Error) < 0.6`; its dwell transitions use step time greater than 3000 ms. A completed capture can leave the accepted target active in Hand. A finite trial duration bounds acquisition. Local abort and recovery remain available independently of PC communication.

The summer outputs feed `HLL_01` and `HLL_02`, then `X_out` and `Y_out` on `Local:4:O.Ch00.Data` and `Local:4:O.Ch01.Data`. The operator reports that Off holds the last summer outputs. The integrators (`INTG_03`, `INTG_04`) are upstream of those enables. Observe the commands through the Off-to-Hand transition before the first trial. The HLL limits apply to servo commands. Use independently confirmed touchpad bounds and a maximum X step to validate `TargetX`.

## Periodic task and ownership

1. **Idle and arm.** On startup invalidate the previous arm. A local deliberate arm action checks experiment mode, ball present and operator permissives, then issues a fresh positive DINT ID. Advance the ID across trials and restarts. After a project restore or counter reset, clear pending requests and resynchronize with the PC before arming. Give the arm window a finite PLC timeout. A stale request, new network connection or held button cannot start a trial.
2. **Accept once.** While armed, use `CPS(BNP_Request, WorkingRequest, 1)` to take one consistent copy. Ignore mismatched IDs. For a matching ID, consume the arm, copy to `BNP_Accepted`, and validate the entire request before changing any settings. Require finite values, a nonzero bounded step, an absolute target inside the measured operating area, stable starting conditions on both axes and a supported mode (0 or 1). For mode 1 validate all four candidate settings against PLC-owned operating limits and allowed changes. Publish aborted with a fault code and zero rows for a rejected request. Use one PC request writer per arm.
3. **Prepare at the existing reference.** Save the pretrial reference, gains and filters. Mode 0 preserves the active tuning. Mode 1 applies all four approved X settings together at a task boundary. Map PreFilter and PostFilter to the verified adjustable parameter of the LPF before and after DERV respectively. Record its member, units and valid range in the project revision. Y stays under its baseline controller. Read the settings back into `BNP_Applied`. Publish running after latching the accepted command. Require both axes to establish baseline again after any tuning change, with a finite timeout.
4. **Apply and record.** At the beginning of the control task choose either the original X reference (baseline samples) or the accepted target (all remaining samples). Feed that effective reference into the existing loop with explicit ownership over HMI/pattern commands. After the loop executes, append one elapsed timestamp and the X/Y references and positions used by that execution at the same index, then increment the count. Use actual clock differences from a locally verified time source and abort on clock discontinuity. Put a hard bound on duration and check array bounds before every append.
5. **Finish or abort locally.** On loss of the local permit, invalid touch, excessive Y deviation, output/edge limit, conflicting change to settings, or timeout, freeze the valid prefix and a distinct nonzero fault code. While armed with no matching request, a cancel/timeout returns to idle. For a running trial, local stop and the finite PLC supervision must work even with the Ethernet cable removed. End by returning control to the plant's reviewed recovery mode and restoring the known baseline settings through the normal transition logic. Freeze all data and publish complete or aborted **last**. Before the next overwrite, publish the new generation/state **first**. Preserve the terminal record until explicitly released locally; retrieval is read-only and repeatable. Define fault codes and recovery actions in the school project.

Commission the interface with the operator at the panel using the rig’s normal powered Hand setup. Exercise stale ID, out-of-range request, repeated request, permit loss and interrupted PC communication. Verify that no rejected candidate changes the active settings and that a duplicate cannot trigger a second step. Then compare one small step using the existing gains against a Studio trend. Check the actual reference edge, units, clock intervals, both feedback traces and applied values before using a large step.

## Operator commands

Set `$route` to the verified 5380 address as in the [connection guide](COMMISSIONING.md). Choose a new directory per retrieval. Commands below prompt for the rig-specific values.

```powershell
$client = ".\.venv\Scripts\bnp-plc.exe"
& $client --path $route status
$arm = Read-Host "Fresh locally armed ID shown in Studio"
$target = Read-Host "Approved absolute X target in calibrated units"
& $client --path $route step --arm-id $arm --target-x $target
& $client --path $route status
# Once the status is complete or aborted:
& $client --path $route fetch --arm-id $arm --out "data/raw/arm-$arm"
# Analyze a complete X step:
.\.venv\Scripts\bnp-autotune.exe "data/raw/arm-$arm/trial.csv" --output-dir "reports/arm-$arm"
```

For a tuning trial, add `--tuning KP KD PRE POST` to the step command, replacing each placeholder with the approved X setting. Omitting the option selects a baseline trial. A successful step response from the CLI means the PLC acknowledged the request. If acknowledgement is lost, read status and inspect the local station before any further command. The client sends the write once. A loss of connection does not stop an executing trial.

On fetch, optionally pass `--unit` and `--project-revision` with verified values, e.g. the unit used by both axes and the running L5X revision identifier. Raw CSV and JSON are saved together in a new directory. JSON distinguishes complete from aborted and records the requested settings, actual sampled settings, PLC identity, nominal cadence and fault. A rejected trial can have zero samples. Keep aborted runs for diagnosis and exclude them from tuning comparisons. The analyzer uses actual PLC timestamps. Its default X settling band and 0.2-second hold are research defaults. The future pattern timer needs the agreed two-dimensional tolerance and three uninterrupted seconds at **each** of five locations.
