---
type: note
controller: "[Controller]"
---
# Mechanics

<!-- What the machine physically does, in the code's vocabulary: positions,
actuators, sensors, the states the code distinguishes. Include a truth table
of sensor states per position, with the code's tag for every row. When
documents letter or number things differently from the code, say which is
canon here and reletter the documents in their reference notes. -->

## Positions

| | Position A | Position B |
|---|---|---|
| Drive target | | |
| Sensors (code tag, physical device) | | |
| Actuators engaged | | |
| Locked flag | | |

## Sensor truth table

| Sensor / signal | Pos A | Pos B | Moving |
|---|---|---|---|
| | | | |

## Sensing layers (from field to status)

<!-- Field device -> input channel -> alias tag -> dual-channel monitor ->
verified state -> position flag. One line per layer with the AOI names. -->
