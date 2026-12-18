# Death Star Countdown Watch Face

Domain vocabulary for a personal Wear OS watch face synthesizing the *Star Wars: Episode IV – A New Hope* (1977) Rebel War Room circular tactical table with the Death Star Overbridge digital countdown.

## Language

**Orbital Cycle**:
The recurring 60-minute hourly progression (`:00` through `:59`) that drives the Death Star's counter-clockwise circumnavigation around Yavin Prime toward firing clearance on Yavin 4.
_Avoid_: Timer, sweep period, hour loop

**Occluded Approach**:
The opening five-minute phase (`:00` through `:04`) of an **Orbital Cycle** when the Death Star emerges behind Yavin Prime's limb, showing a full **Safe Sector** and no **Firing Wedge**.
_Avoid_: Opening phase, hidden phase, start state

**Circumnavigation**:
The 54-minute middle phase (`:05` through `:58`) of an **Orbital Cycle** during which the **Firing Wedge** expands counter-clockwise as the **Safe Sector** narrows toward Yavin 4.
_Avoid_: Sweep phase, active orbit, mid-cycle

**Firing Wedge**:
The expanding red sector anchored at the Death Star and bounded by the **Tangent Sightline**, representing cleared firing arc as the **Orbital Cycle** advances.
_Avoid_: Red cone, red pie, attack arc

**Safe Sector**:
The shrinking emerald-green occluded region enclosing Yavin 4 behind Yavin Prime's limb, representing time remaining before firing clearance in the **Orbital Cycle**.
_Avoid_: Green wedge, safe zone, buffer arc

**Tangent Sightline**:
The live dividing line running from the Death Star tangent to Yavin Prime's limb that separates the **Firing Wedge** from the **Safe Sector**.
_Avoid_: Dividing line, horizon line, sweep hand

**Clearance Lock**:
The climactic visual state at the end of an **Orbital Cycle** when the **Safe Sector** pinches to zero and both broad wedges collapse into a focused red-orange firing beam onto Yavin 4.
_Avoid_: Firing mode, alarm state, zero animation

**Primary Clock**:
The high-contrast time-of-day readout (`HH:MM`) positioned in the open upper hemisphere for immediate wrist-glance legibility.
_Avoid_: Main time, clock label, header clock

**Countdown Readout**:
The secondary Overbridge-styled digital readout showing time remaining in the current **Orbital Cycle**.
_Avoid_: Sub-clock, timer text, secondary clock

**Telemetry Slot**:
A user-configurable Wear OS complication region styled with diegetic 1977 Rebel tactical typography, hairline brackets, and monochrome HUD-tinted icons.
_Avoid_: Widget, bubble, badge, complication pill
