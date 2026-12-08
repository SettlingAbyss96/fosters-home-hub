# The apartment in 3D

*Level 2. Status: spec. Scanning the apartment, rebuilding it as a clean model with real dimensions,
and using that to place sensors, try lighting and pick furniture before ordering any. The same
model feeds the airflow sim ([airflow.md](airflow.md)) and the climate plan
([climate.md](climate.md)).*

Whether a sofa fits an alcove comes down to two measurements and how wrong each of them might be. If
the gap is $`W_g`$ and the sofa is $`W_s`$, each known to within $`\sigma`$, it fits with
reasonable confidence when

```math
W_g - W_s > 2\sqrt{\sigma_g^2 + \sigma_s^2}
```

A laser distance meter is good to about ±2 mm, so with one on the gap the bigger error is the
listing rounding the sofa to the nearest half centimetre, and a margin of a centimetre or so is
enough to order on. A phone LiDAR scan is good to about ±1 cm
on objects in Luetzenburg's tests, and it drifts as the scan goes on (±10 cm over a 130 m cliff), so
over a whole room I'd expect a couple of centimetres. That puts the margin it can promise at 4 or 5
cm, fine for lighting and airflow and no good for an alcove.

So the scan is the reference, the laser is the dimensions, and the model gets drawn clean from both.

## Measuring

A Bosch laser distance meter, borrowed for a day, is the part I'd trust, so the scan comes first.
With the scan processed, the model shows what it's unsure of, and the day with the meter goes on
exactly those numbers plus the ones that have to be right whatever the scan says:

- Every wall corner to corner at about a metre up, and both diagonals of each room, which is what
  catches a room that isn't square
- The ceiling height at several spots, and at every step, beam or slope
- Every window: the width inside the frame at the top, middle and bottom, the height, the sill and
  head heights and the depth of the recess, since the blinds mount inside it and get ordered off
  these
- Every door, with the gap under it, which is the bedroom's only way for air out with the door shut,
  which side the hinges are on and how far it swings
- Every supply vent and return grille, its size and its distance from two walls and the floor or
  ceiling
- The fan's blade span, the height of the blades and the drop from the ceiling
- The thermostat and where each sensor's meant to go
- Every piece of furniture I own: width, depth and height, plus the heights that set how it's used,
  like a seat, an arm, a desk top or a shelf, and the range of anything that moves: a desk that goes
  up and down, a table that extends, a recliner, how far a chair pulls out
- Any gap a piece of furniture is meant to fit

A tape does the short ones. All of it goes in a table in the house folder, never in this repo, since
a floor plan with measurements is exactly the kind of thing [privacy.md](privacy.md) keeps at home,
and the same goes for every scan below.

## Scanning

The aim is to keep as much raw data as the phone can give and do the processing on the PC, because
the software for turning it into a model keeps getting better and raw data can be processed again
later where a finished mesh can't. The phone's a 17 Pro, so it has LiDAR, and the core of it is
Stray Scanner. It's open source and saves everything: the colour video, the LiDAR depth for every
frame with its confidence, the camera's position for every frame and the lens calibration. On the PC
that becomes a mesh through Open3D, the walls and floors get fitted as planes, and the planes get
checked against the laser numbers before they turn into the FreeCAD shell. The camera positions
drift a little over a long pass, so I'd scan in loops that come back to where they started, which
gives the processing something to correct against.

Anything that moves has to stay put while its room is scanned. Stray fuses every frame into one
mesh, so a chair that gets nudged between passes comes out twice, or as a ghost of both. Each room
gets done in one go with the doors and blinds in a position I write down, the bags, laundry and
boxes taken out since they won't be there next week anyway, and nobody walking through. The room
passes come first with everything where it lives, and only then do pieces get pulled away from the
wall for their own close-up passes, so the room scan never sees them moved.

The furniture gets passes of its own, each piece close up, a metre or so away, and all the way round
where it can be reached. Close is where the LiDAR is at its best, around a centimetre, and a piece
scanned from across the room is mostly guesswork about its back and sides.

Two quick passes go alongside it, mostly as cross-checks:

- A RoomPlan capture, which takes a minute and gives its own guess at the walls, doors and windows
  as sized boxes. Apple doesn't publish an accuracy figure for it, so it's a second opinion to
  compare against, not the source
- ProRAW photos of every surface with plenty of overlap. Stray's frames are compressed video, so
  the stills carry the colour and texture for materials, and photogrammetry if the LiDAR turns out
  too soft somewhere

The tall ceilings need their own pass. Apple gives the LiDAR about 5 m of range, so from standing a
high ceiling is near the edge of it and seen at a shallow angle across most of the room, which is
where depth gets noisy. The phone also works out where it is from what the camera sees, and a blank
white ceiling gives it almost nothing, so pointing straight up for long is how a scan drifts. I'd go
slowly with a wall edge or a corner always in frame, start and finish the pass on something with
detail, maybe put the phone on a pole to get closer, and keep only the confident depth for the
ceiling when it's processed. The laser meter takes the ceiling height at several spots, and at every
step, beam or slope, since those edges are where warm air gets trapped and the CFD needs them right.

The fan gets scanned off and still, because spinning blades come out as a smeared disc and can throw
the tracking. Even stopped, a blade a centimetre or two thick is too thin for the phone's depth to
get right, and the CFD only wants it as a disc anyway, so the laser meter takes the blade span, the
height of the blades and the drop from the ceiling.

For the lighting later, a set of bracketed exposures from a few fixed spots at a few known lamp
settings, with the eye-level sensors logging lux at the same time, so the renders have something
real to be checked against.

Gaussian splats are the prettiest thing a phone can capture now and useless here, because the
lighting is baked into them and the whole point of the model is to change the lighting.

## Rebuilding it

The shell gets drawn in FreeCAD from the laser dimensions, with the scan underneath to catch what I
forgot to measure: walls, openings, vents, windows and the ceiling. It's parametric, so when a
measurement turns out wrong it's one number to change, and it exports a clean solid for the CFD.
Blender takes the shell for everything visual, with the furniture as separate objects to move
around. Comparing the scan against the laser numbers along the way gives the scan's real error in
this apartment, which is worth knowing before trusting it for anything I didn't measure.

## Lighting

Blender's Cycles renders physically, so the lamps go in with their real lumens and colour
temperature from the box or the spec sheet, as IES profiles where the maker publishes one. The
surfaces need reflectances, and white paint is somewhere around 80% to 90%, which I'd start from and
then tune. The tuning is what makes it more than a pretty picture. The eye-level light sensors on the
room nodes ([esp32.md](esp32.md)) read real lux at known spots, so the render at those spots has to
match them at a few lamp settings before I'd trust it for anything new. If Cycles won't line up,
Radiance is the tool lighting people validate against, and DIALux evo is free for plain lux plans.

Once it matches, each look in [lighting.md](lighting.md) can be rendered at its real levels and
colour, including the 30 lux wind-down, and a new lamp can be tried in a corner before it's bought.

## Furniture

Everything I own gets drawn as its own clean object, so it can be picked up and moved around the
model. Each piece starts from its close-up scan for the shape, gets its overall size and the heights
that matter set from the tape numbers, and is drawn back as simple solids: a sofa is a base, a back,
two arms and the cushions, a table is a top and four legs where the legs really are. The scan is good
to about a centimetre on a piece that size and the tape to a few millimetres, so the outline is what
the tape says and the scan fills in the shape between. Where I know the make and model, the maker's
dimensions get checked against both, and their 3D model used if there is one.

Things that move get drawn so they move. A door turns on its hinge, with its swing drawn on the
floor, since a sofa that blocks a door only shows up once the door opens. A desk that goes up and
down, a table that extends and a recliner get their real range, and a chair gets the space it needs
pulled out, which is the part a floor plan always forgets. The blinds get their open and closed
positions, and the fan stays a disc.

Every piece sits with its origin on the floor at its centre, so it can be dragged and turned without
sinking into the floor, starts where it is today so the first render looks like the apartment, and
lives in its own collection by room, so a layout can be tried and thrown away without touching the
original.

Things I'm thinking of buying go in the same way, as boxes at the listing's dimensions first, for
whether they fit and whether there's still room to walk past, which is where most furniture goes
wrong. Then the seller's 3D model if there is one, for how it looks under the real lighting.
Anything that goes in a tight spot gets the sum at the top with tape or laser numbers, never scan
numbers.

## Sensors

The model is also where the sensors get placed, before any holes or adhesive. A radar has a field of
view, so the bedroom node's cone can be drawn from the foot of the bed to check it covers the bed and
the desk band. Temperature sensors want a spot away from the supply vents, the windows and the sun,
and the airflow sim says which spots read the room's real temperature instead of a draught.
