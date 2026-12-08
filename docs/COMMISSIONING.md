# Connect the tuning PC to the plate

The school workstation maintains and downloads the Studio 5000 project. This PC uses the free Python pycomm3 driver for EtherNet/IP explicit messaging to a named CompactLogix or ControlLogix endpoint. The PLC continues to execute both position loops. Confirm the controller catalog number and firmware before choosing the route. [Driver connection paths](https://pycomm3.readthedocs.io/en/stable/getting_started.html)

## At the school workstation

1. Record the catalog number, firmware, chassis slot if applicable, controller name, and the existing port mode, addresses and subnet masks. Save the running project and export the controller or relevant routines, tags and data types as L5X. Verify that the online and offline projects agree.
2. Identify the port intended for the tuning PC. For example, a CompactLogix 5380 in Dual-IP mode uses an address per port on separate subnets. In Linear/DLR mode the two connectors share one logical interface and the PC joins the same Ethernet network. Check the actual model's manual and the existing topology, especially if either port is part of a ring. A free socket alone does not establish isolation. Preserve the school's existing addressing and port mode. [Rockwell Ethernet specifications](https://literature.rockwellautomation.com/idc/groups/literature/documents/td/5069-td002_-en-p.pdf)
3. Confirm a free PC address with the lab, use the corresponding subnet mask, and connect the dedicated Ethernet adapter. A directly connected subnet needs no gateway on that adapter. Leave bridging and Internet Connection Sharing off. Avoid overlapping the PC's Wi-Fi and wired routes.
4. Inspect the *actual* names, scopes, types and External Access settings for X/Y position, reference, gains and filters. Use the I/O and function-block properties to identify the filter parameter and its units. Note which routine owns each reference in each mode. The existing [screenshot review](PLC_INTEGRATION.md) provides candidates. Read Only suffices for observation. [Rockwell tag access settings](https://literature.rockwellautomation.com/idc/groups/literature/documents/rm/1756-rm094_-en-p.pdf)

## First read from the tuning PC

From the repo directory in PowerShell, install once and read the verified endpoint. For a chassis with an Ethernet module, set `$route` to the driver path for the CPU slot. The TCP test uses only the IP address.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[plc]"
$plcIP = Read-Host "PLC Ethernet address"
Test-NetConnection -ComputerName $plcIP -Port 44818
$route = $plcIP
.\.venv\Scripts\bnp-plc.exe --path $route probe
```

The probe prints controller identity and each candidate value, type or individual read error. Compare identity with Studio, then compare stationary reference and measured coordinates at two known touchpad positions. For program-scoped tags, supply verified names explicitly, e.g. `probe Program:MainProgram.X_ref Program:MainProgram.X_pos`. A successful TCP test establishes reachability only. If the probe fails, check the CPU route, controller access/security configuration, tag scope and External Access on the school workstation. [Symbolic tag addressing](https://pycomm3.readthedocs.io/en/stable/usage/logixdriver.html)
