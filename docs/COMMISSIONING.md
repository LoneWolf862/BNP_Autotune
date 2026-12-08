# Connect the tuning PC to the plate

The rig has an Allen-Bradley CompactLogix 5380 with 5069-IF8 analog input and 5069-OF4 analog output modules. The school workstation maintains and downloads the Studio 5000 project. This PC uses the free Python pycomm3 driver for EtherNet/IP explicit messaging to the 5380 at its existing IP address. The PLC continues to execute both position loops. [Driver connection paths](https://pycomm3.readthedocs.io/en/stable/getting_started.html)

## At the school workstation

1. Record the catalog number, firmware, chassis slot if applicable, controller name, and the existing port mode, addresses and subnet masks. Save the running project and export the controller or relevant routines, tags and data types as L5X. Verify that the online and offline projects agree.
2. Identify the port intended for the tuning PC. For example, a CompactLogix 5380 in Dual-IP mode uses an address per port on separate subnets. In Linear/DLR mode the two connectors share one logical interface and the PC joins the same Ethernet network. Check the actual model's manual and the existing topology, especially if either port is part of a ring. A free socket alone does not establish isolation. Preserve the school's existing addressing and port mode. [Rockwell Ethernet specifications](https://literature.rockwellautomation.com/idc/groups/literature/documents/td/5069-td002_-en-p.pdf)
3. Confirm a free PC address with the lab, use the corresponding subnet mask, and connect the dedicated Ethernet adapter. A directly connected subnet needs no gateway on that adapter. Leave bridging and Internet Connection Sharing off. Avoid overlapping the PC's Wi-Fi and wired routes.
4. Inspect the *actual* names, scopes, types and External Access settings for X/Y position, reference, gains and filters. Use the I/O and function-block properties to identify the filter parameter and its units. Note which routine owns each reference in each mode. The existing [screenshot review](PLC_INTEGRATION.md) provides candidates. Read Only suffices for observation. [Rockwell tag access settings](https://literature.rockwellautomation.com/idc/groups/literature/documents/rm/1756-rm094_-en-p.pdf)

Record the IF8 channel numbers, electrical range, engineering-unit scaling, requested packet interval (RPI), notch and digital filters. Check the OF4 channel scaling, clamps and program/fault behavior. Trace each position and command through the routines. Module filtering affects sample freshness independently of the two software LPFs in each PD path. [Compact 5000 analog I/O manual](https://literature.rockwellautomation.com/idc/groups/literature/documents/um/5069-um005_-en-p.pdf)

## First read from the tuning PC

From the repo directory in PowerShell, install once and read the verified endpoint. Use the embedded port's IP directly for this controller.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[plc]"
$plcIP = Read-Host "PLC Ethernet address"
Test-NetConnection -ComputerName $plcIP -Port 44818
$route = $plcIP
.\.venv\Scripts\bnp-plc.exe --path $route probe
```

The probe prints controller identity and each candidate value, type or individual read error. Compare identity with Studio, then compare stationary reference and measured coordinates at two known touchpad positions. For program-scoped tags, supply verified names explicitly, e.g. `probe Program:MainProgram.X_ref Program:MainProgram.X_pos`. A successful TCP test establishes reachability only. If the probe fails, check the CPU route, controller access/security configuration, tag scope and External Access on the school workstation. [Symbolic tag addressing](https://pycomm3.readthedocs.io/en/stable/usage/logixdriver.html)

## Verify a write without moving the plate

On the school workstation create a controller-scoped base tag named `BNP_CommsTest` of type DINT with Read/Write external access. Verify in Studio that it has no aliases or logic references and is reserved for this check. On the tuning PC, choose an integer different from its current value. The command only accepts the fixed scratch tag. It leaves the new value in place for comparison with the Studio tag monitor.

```powershell
.\.venv\Scripts\bnp-plc.exe --path $route test-write 42
```

## Record a first step with the existing program

Once the readings match, start the following read-only recording. Have the operator command one small X reference change through the existing controls after a few seconds of baseline. Hold Y fixed and leave enough time to observe settling. The example requests a 20-second recording at 50 ms intervals. Choose a practical interval after checking observed read times.

```powershell
.\.venv\Scripts\bnp-plc.exe --path $route record --duration 20 --period 0.05 --out data/raw/first-step
.\.venv\Scripts\bnp-autotune.exe data/raw/first-step/trial.csv --output-dir reports/first-step
```

For different tag names pass `--tags X_REF X_POS Y_REF Y_POS` in that order. Supply `--unit` and `--project-revision` when known. The CSV preserves the start/end time of each grouped read and uses its midpoint for analysis. The PLC may execute between tag reads. The edge and measured response can each be uncertain by a poll interval or more. Inspect this trace for mapping, sign, noise and approximate time scale. Interrupted reads preserve the valid prefix with the outcome in JSON.

Use the [supervised trial interface](PLC_TRIAL.md) for repeatable PLC-timed steps and recordings. Start with the existing stable gains. Increase the step size within the measured operating region. The eventual five-target pattern requires a measured two-axis acceptance region and a continuous three-second dwell at each point.
