# Where the air goes

*Level 3 to 4. Status: spec. A simple CFD of the apartment, set up from measurements and checked
against the sensors, to see where the heated and cooled air goes and what's worth changing. The
geometry comes from [model.md](model.md), and the sensors are the ones [climate.md](climate.md)
already wants.*

Here's my problem with most room CFD. The pictures are gorgeous, rainbow streamlines curling out of
a vent, and they look exactly as convincing whatever went in, so a guessed vent flow and a guessed
wall temperature come out looking like a measurement. A room sim is only as good as its boundary
conditions, and in a home those are almost always made up. This one gets measured inputs and gets
checked against sensors that were in the room the whole time, and if it doesn't match them it
doesn't get believed.

## What I want out of it

- Where each supply vent's air goes, and which corners it never reaches
- What the cold windows do: how far the downdraught off the glass runs across the floor, and what a
  closed cellular shade does to it
- The bedroom with the door shut, because plenty of apartments have no return in the bedroom, and
  then the air pushed in has nowhere to go but the gap under the door
- How much the tall rooms layer with the heating on, and what the ceiling fan does to that at each
  speed and in each direction
- Which spots read the room's temperature and which read a draught, for where the sensors and the
  thermostat should be
- What changes are worth trying: deflectors on the vents, which way a register points, furniture off
  a return, the ceiling fan, the door open

## The model

Steady flow with buoyancy on, since half of what matters here is warm air rising and cold air
sinking, with the RNG k-ε turbulence model. Chen compared five k-ε variants on room airflow in 1995
and found RNG slightly better than the standard one, and also that none of them get the secondary
recirculation in a room right, which is a decent reminder of how far to trust the small eddies.

The geometry is the FreeCAD shell from [model.md](model.md), simplified on purpose: rooms, doors,
the windows as cold surfaces, furniture as blocks, and the vents and returns as openings. At 5 cm
cells a 5 by 4 by 2.5 m room is

```math
\frac{5}{0.05}\times\frac{4}{0.05}\times\frac{2.5}{0.05} = 100 \times 80 \times 50 = 400{,}000 \text{ cells}
```

before refining near the vents and the glass. The tall rooms cost more, since the count goes up
with the height. The whole apartment is a few million, which the PC can run, probably in hours.

The ceiling fan goes in as an actuator disk, a thin disc that gives the air the push the blades
would, instead of spinning blades, which would need a moving mesh and a transient run for a question
that needs neither. OpenFOAM has a fan pressure-jump boundary and a rotor disk source for this.

It's OpenFOAM, with FreeCAD's CfdOF workbench as the front end if its buoyant solvers cover this and
plain OpenFOAM case files if they don't, and ParaView to look at the result. CfdOF runs OpenFOAM on
Windows through BlueCFD-Core or OpenCFD's MinGW build. SimScale would be easier, but its free plan
makes every project public, and a measured floor plan of where I sleep isn't going in a public
library.

## Boundary conditions, measured

| Input | How |
|---|---|
| Supply flow at each vent | a vane anemometer averaged across the grille, times its free area. Rough, but measured |
| Supply air temperature | the vent probe from [climate.md](climate.md) |
| Window surface temperature | an infrared thermometer, or a probe stuck to the glass |
| Walls | outside walls from $`T_{\text{out}}`$ and the fitted $`UA`$, walls to the neighbours at about room temperature |
| Ceiling fan | blade span with the laser meter, speed from a slow-motion video at each setting, and the anemometer under it for the push. The Raptor can catch a blade's pitch if it matters |
| Heat sources | me at about 100 W, and the computer at whatever the desk plug says it draws |

## Checking it

The room nodes sit at known spots in the model, the main room's at two heights, so the sim has to land
on their readings before anything else gets looked at. The comparison runs on a cold day with the
heating on long and steady, and if it's off by more than a degree or so the boundary conditions get
fixed first. An incense stick at the vents and the windows shows which way the air's going, which is
crude and still catches a sim that has it backwards.

The sensors can answer some of it without any CFD. The SCD41 makes the bedroom a tracer gas test
every night: after I leave in the morning the CO2 decays back towards outdoor air, about 420 ppm, and
the rate it falls at is the air change rate,

```math
n = \frac{1}{t}\,\ln\frac{C_0 - C_{\text{out}}}{C_t - C_{\text{out}}}
```

in air changes per hour for $`t`$ in hours. Comparing nights with the bedroom door open and shut,
on how high the CO2 gets and how fast it falls, gives the door's effect straight from the data, and
the sim should agree with that too.

## What I'd like to find out

A closed shade keeps the room's air off the cold glass, but the air trapped behind it still cools and
sinks, and it has to come out at the bottom somewhere. Does a tight shade with side channels kill the
draught across the floor, or does it just move it down to the sill?

## References

- [Chen, comparison of different k-ε models for indoor air flow computations (Numerical Heat Transfer B, 1995)](https://www.osti.gov/biblio/137115): RNG recommended for rooms, slightly ahead of the standard model
- [CfdOF, the FreeCAD front end for OpenFOAM](https://wiki.freecad.org/CfdOF_Workbench)
- [SimScale's plans](https://www.simscale.com/pricing/): the Community plan's projects are public
