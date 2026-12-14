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

### IKEA first

Most of what I'd buy comes from IKEA, partly because I like the designs and partly because it's a
short drive, so anything going in a tight spot can get a tape on it in the showroom before it's
bought. It's also the easiest of the big retailers to model from. A product page that shows "View in
3D" loads a GLB file, and the browser can save that one at a time for a model nobody else sees.
They're web preview models, so the scale, orientation and detail vary from product to product, and
IKEA doesn't license them for anything beyond looking, which is fine for a private model and is why
none of them ever goes in a repo.

Every one gets rescaled on import to the width, depth and height in the product's spec table, since
that's the number IKEA stands behind and the preview mesh isn't. A small Blender script does the
import and the rescale and puts the article number on the object, so the model doubles as a
shopping list. Where there's no 3D file, a box at the spec dimensions does the job. The things IKEA
sells as systems, the PAX wardrobes and the kitchens, have planners of IKEA's own that know the parts
and the rules, so those get planned there and come over as boxes. IKEA Kreativ can't export its
scans, so it stays a quick look on the phone.

Anything from somewhere else goes in as a box at the listing's dimensions, for whether it fits and
whether there's still room to walk past, which is where most furniture goes wrong, and then the
maker's 3D model if there is one. Anything in a tight spot gets the sum at the top with tape or laser
numbers, never scan numbers.

## Sensors

The model is also where the sensors get placed, before any holes or adhesive. A radar has a field of
view, so the bedroom node's cone can be drawn from the foot of the bed to check it covers the bed and
the desk band. Temperature sensors want a spot away from the supply vents, the windows and the sun,
and the airflow sim says which spots read the room's real temperature instead of a draught.

## What the house gets from it

The part of all this that the house itself runs on is small, a file of coordinates in one frame
lined up with true north: each room as a polygon, each window as its corners, the way it faces and
the depth of its recess, every node and lamp as a position with its entity id, the furniture as
outlines, and room ids that match Home Assistant's areas. It lives in the private house repo, and the
code that reads it lives here with no coordinates in it. Almost nothing off the shelf reads a file
like this yet, so most of what follows is code of my own.

- Sun on the furniture. Each window projected along the sun's direction from pvlib lands as a patch
  on the floor and the furniture, which gives sensors like "sun on the sofa" and "sun on the TV" for
  the blinds ([blinds.md](blinds.md)). Adaptive Cover gets partway with one glare distance per
  window, and nothing I've found works out the patch. The same geometry gives the sun on each
  window in W/m², which is the $`S`$ the heat model in [climate.md](climate.md) wants
- Light where I'm sitting. Light from several lamps adds up, so with $`d`$ the lamp levels and
  $`A`$ the lux each one puts at each seat, the light at the seats is $`E = A\,d + E_{\text{day}}`$,
  and finding the $`d`$ that gives the evening's 30 lux at the seat the radar says is taken is a
  small least-squares problem. $`A`$ gets measured, one lamp at a time at night against the
  VEML7700s, and the model fills in the seats with no sensor. The solver asks the arbiter at its own
  priority like everything else ([control.md](control.md)), so my hand and the looks still win
- Voice that knows where things are. Home Assistant gives the agent names and areas and no
  positions, and SMH-Bench found models get a lot worse once a command depends on where things are,
  one dropping from 87% to 53%. So the geometry stays in code, as scripts the agent can call like
  `devices_near` and `light_where_i_sit`, and the lamps get aliases written from the model, like
  "floor lamp, left of the sofa"
- Where the radar points. The LD2410C only gives a distance, so the model is where its mount and its
  distance bands get chosen to match where people sit. Which end of the sofa someone's on needs an
  LD2450, which gives positions and runs polygon zones on the chip
- The dashboard, last. The lit-layers trick from the Sweet Home 3D plugin works just as well from
  Blender: one render with everything off and one per lamp from the same camera, blended in a
  picture-elements card, physically lit and nothing for a wall tablet to draw. Plenty of people who
  built 3D floor plans say they hardly look at them, which is why it's last

The room's shape goes to the sound as well, for where the sub should stand so every seat gets even
bass ([sound.md](sound.md)).

The same file is what makes virtual sensors possible, lux at every seat and the feels-like
temperature by a cold window, worked out instead of measured ([virtual.md](virtual.md)).

In the order I think they pay off: the coordinates file, the sun on the furniture and the windows,
the measured lux table, the voice scripts, the heat model fit, the furniture library with Cycles
checked against the lux sensors, an LD2450 if the sofa turns out to matter, and the dashboard.

## References

- [Luetzenburg, Kroon and Bjørk, the iPhone 12 Pro LiDAR in geosciences (Scientific Reports, 2021)](https://doi.org/10.1038/s41598-021-01763-9): ±1 cm on objects over 10 cm, ±10 cm over a 130 m cliff
- [Download IKEA furniture as 3D models (Digital Production, 2026)](https://digitalproduction.com/2026/02/09/download-ikea-furniture-as-3d-models-minus-the-trolley/): what the product-page GLBs are, and what they aren't
- [pvlib](https://pvlib-python.readthedocs.io/): sun position and the sun on a tilted plane
- [SMH-Bench (2026)](https://arxiv.org/html/2606.01912): voice agents on smart homes, and how they fall off on commands that depend on where things are
- [Home Assistant, exposing scripts to the voice agent](https://www.home-assistant.io/voice_control/exposing_scripts_to_llms/)
- [ESPHome LD2450](https://esphome.io/components/sensor/ld2450/): three targets with positions, polygon zones on the chip
- [home-assistant-floor-plan](https://github.com/shmuelzon/home-assistant-floor-plan): the Sweet Home 3D plugin behind the lit-layers trick
