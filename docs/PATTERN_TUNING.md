# Tune X on the existing five-location pattern

The quickest measured experiment in `BNP_AUTOV0.2.L5X` uses the operator’s normal SW_6 Auto pattern. The PC observes both axes over A2. It scores the same leg on each pass and selects one X gain to try next. The operator approves each candidate through a commissioned, PLC-bounded gain interface. V0.2 has the pattern and the local arm latch. The gain approval interface still needs commissioning.

[Open the routine whiteboard](controller/diagram.html#pattern-tuning).

## 1. Measure the existing tune

Run these in PowerShell in the project directory. Start the recorder, then operate the existing pattern locally. Allow the pattern to complete the X-only leg twice. Each capture uses a new raw directory. A 120-second timeout also saves observations if the ball never completes the leg.

```powershell
$plc = ".\.venv\Scripts\bnp-plc.exe"
$tune = ".\.venv\Scripts\bnp-autotune.exe"
$rev = "BNP_AUTOV0.2"  # Enter the actual running revision.
$base = "data/raw/baseline-" + (Get-Date -Format "yyyyMMdd-HHmmss")
& $plc --path 192.168.77.1 pattern-record --duration 120 --command-traces --legs 2 --project-revision $rev --out $base
& $tune pattern score $base
& $tune pattern laps $base
```

The reference goes from `(6.3, −6)` to `(−6, −6)`. The next move to `(−6, 6.2)` marks the end of this leg. The chart enters its dwell when both error magnitudes are inside the X and Y entry bands of 0.4 and 0.6. Its dwell transition tests `Step_015.T > 3000`. The report subtracts three seconds from the edge-to-edge period to estimate travel and settling, including time lost to failed dwell attempts. The reported interval accounts for polling uncertainty at both edges. It also reports observed negative-direction X overshoot and peak absolute Y error in PLC position units. Studio step timers count elapsed milliseconds. [Rockwell step timer reference](https://www.rockwellautomation.com/en-us/docs/studio-5000-logix-designer/38-02/contents-ditamap/studio-5000-logix-designer/sequential-function-chart-editor/define-the-steps-of-an-sfc-process/connect-steps/step-properties---general.html)

The recorder looks for Auto and both axis enables, SW_6 on, SW_3 through SW_5 off, the stop input clear, constant tuning and no observed output-limit alarms throughout each scored leg. It requests a grouped read every 50 ms and saves actual start/end times. Brief events between polls are outside the PC measurement. Inspect `issues` if the result has no score. A recording started partway through a leg waits for the next full entry. A recording that ends during a leg is flagged. Keep interrupted and non-settling runs with the experiment history. A failed or saturated candidate calls for local recovery and review before further tuning.

### The 20-second goal

`pattern laps` times the repeated SW_6 sequence from one upward Y command at X = −6 to the next identical command. It requires all five targets in order, stable settings, continuous Auto operation and adequate polling coverage. It reports each move including its hold, time above the 15-second total dwell, and limit-alarm sample counts. A measured lap qualifies as under 20 seconds when the upper end of its timing interval is below 20 seconds. A capture that starts while the pattern is already running may need three X moves to bracket two full laps. Use `--legs 3` in that case. If the event is judged from a panel start to the fifth dwell, use those official start and finish events for final acceptance.

`--command-traces` adds the numeric input, output and configured limits of `HLL_01` (X) and `HLL_02` (Y) to the raw CSV. Compare the requested and limited commands during a flagged move to see where and how far the requested command exceeded a limit. An indicated output limit is distinct from a servo fault. Lap timing still describes that run. Gain search retains its separate rule for rejecting a flagged trial. Review those traces and the intended operating envelope locally before establishing the first gain-search baseline.

## 2. Review one local gain approval

The [Trial_ApproveXKp whiteboard](controller/diagram.html#approve-xkp) has the complete Studio routine, its nine MainProgram tags, status codes and first panel test. In this implementation the operator pulses `StageXKp`, reviews `StagedXKp` and `XKpAtStage` when `XKpStatus = 2`, then approves with the physical Start button. Status 3 records acceptance. Read the active `X_kp` for the result. The interface still needs verification in Studio and commissioning with servo motion inhibited.

The existing `Trial_Command` FBD handles the arm button. `Trial_record` is empty in V0.2. The PC recorder covers acquisition for this experiment. The pattern owns the references and the existing FBD operands remain the applied gains. Only the candidate, its local approval and its limits need a new path.

For a first supervised implementation, stage one `ProposedXKp` REAL from the school workstation. Put the proposed value, the reviewed snapshot and the three limits under **MainProgram**. Keep one active gain, `X_kp`. Enter a minimum, maximum and maximum increment established for this rig by the operator. Start with candidate acceptance disabled until those settings are configured and reviewed. Keep the limits under local ownership.

In **Main**, review a small gain approval routine called after `JSR Trial_Command` and before the PID calls. Stage and display a frozen candidate and current gain before a fresh local Start press in Hand. Require the axis permits and healthy stop condition. On approval, recheck the active gain against the staged starting value, finite values, `min ≤ proposed ≤ max` and `abs(proposed − current) ≤ maxChange`. Consume each approval once on success or rejection and clear pending approval on permit loss, restart or a new proposal. Show the outcome and applied readback. Use one owner for `TrialArmClear`. A previously armed button or changed candidate needs a new approval. Verify held Start, stale proposal, out-of-range, excessive increment, loss of Hand and a valid in-range update with servo motion inhibited under the workstation’s normal procedure.

For the initial local-staging workflow there are **zero new Controller Tags**. The PC reads the actual applied gain with every sample. A later PC staging interface can expose one request after separate review. The dedicated Hand step receiver on the older whiteboard serves a different experiment.

## 3. Compare and iterate

After commissioning the gain interface, record a baseline under that project revision. Use the same revision for all comparison captures. A baseline from V0.2 still measures the rig’s performance before that edit.

```powershell
$low = Read-Host "Commissioned PLC lower X_kp limit"
$high = Read-Host "Commissioned PLC upper X_kp limit"
$change = Read-Host "Trial increment at or below the commissioned PLC maximum"
& $tune pattern next $base --min $low --max $high --change $change
```

If the operator approves the proposed candidate locally, verify the active `X_kp` before running the same pattern. Record two more complete legs. Review X overshoot and Y disturbance alongside speed.

```powershell
$trial = "data/raw/candidate-" + (Get-Date -Format "yyyyMMdd-HHmmss")
& $plc --path 192.168.77.1 pattern-record --duration 120 --legs 2 --project-revision $rev --out $trial
& $tune pattern score $trial
& $tune pattern next $base $trial --min $low --max $high --change $change
```

Supply all comparison captures in chronological order for each iteration. The bounded search tests one adjacent gain at a time and reports median estimated settling, observed timing ranges, worst X overshoot and worst Y error. It credits a speed improvement when all candidate timing ranges fall below all incumbent ranges. Overlapping results favor the established setting. After a worse or indistinguishable trial, it proposes a bounded return toward the best measured gain. Once both adjacent settings have been tested or reached an operating bound, it recommends keeping the incumbent at that increment. A smaller reviewed increment can refine the neighborhood. Operator approval includes deciding whether the recorded overshoot and cross-axis excursion are acceptable. Each proposal uses the gain observed in the last capture as its starting point.

`--parameter` also supports X integral gain, derivative gain and each X filter for later one-at-a-time experiments with their own reviewed limits. Start a new comparison series when changing the parameter under test. Final validation is a timed run of the entire five-location pattern.
