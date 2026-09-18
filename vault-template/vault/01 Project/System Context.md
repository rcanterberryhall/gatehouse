---
type: note
project: "[Project]"
---
# System Context

<!-- One diagram of who talks to whom, then a table of physical locations.
Mermaid renders in Obsidian; keep node labels to catalog number, name, address. -->

```mermaid
flowchart LR
  SUP["Supervisor controller"]
  HMI["HMI"]
  subgraph SSC["[Controller]"]
    STD["Standard task"]
    SAF["Safety task"]
  end
  IO["Remote I/O"]
  DRV["Drive"]

  SUP -- "consumed safety tag" --> SAF
  SAF -- "produced safety tag" --> SUP
  STD -- "produced standard tag" --> SUP
  HMI -- write --> STD
  STD -- read --> HMI
  IO --> SAF
  SAF --> IO
  STD --> DRV
  SAF -- "STO" --> DRV
```

## Physical locations

| Designation (document / code) | Where | Devices |
|---|---|---|
| | | |

<!-- The code labels devices by I/O location, documents by device location.
Record both spellings for the same device here once, then translate by
device, not by prefix. -->

## Other systems

<!-- Supervisor, show control, safety supervisor: one line each with the
document section that describes the interface. -->

## Related

[[Supervisor Interface]] · [[HMI Interface]] · [[Network Plan]] · [[IO List]]
