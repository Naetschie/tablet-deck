# System map

The last tab shows the star system with your location and the distances from there. Tap a place to see its
stations and moons; during a jump the marker moves along. Zoom with two fingers (or + and −), move with one;
"All" shows the whole map again. Without a known
location, the last chosen system appears, otherwise Stanton. Turn it on and off right on the page (`sc_map` in
`config.json`). Places and distances come from [UEX](https://uexcorp.space) (whole gigameters) and are only kept locally
in `sc_map.json`. The hub calculates the positions from them: rotation and mirroring are arbitrary, the area near the star
is drawn enlarged. Moons and cities count as their planet. If the game reports no known place, the last one applies
("last known"). Only the star map in the game can set a route. Not yet tested with real place names from the game.

## Flight time before the jump

The game does not report drive or travel speed in advance. With the map turned on, the hub
therefore measures your quantum jumps and estimates the duration from them, separately per ship: in the map's list and on
the quantum page under "Distance". After the first jump this only covers similar distances; jumps of different length
extend the range. After a drive swap, measuring starts over as soon as two jumps in a row deviate clearly in the same direction; a single
outlier usually does not count. Wrong values drop out after twelve more jumps at the latest. Ship type, distance and
duration of the last twelve jumps are stored (`sc_quantum.json`, stays on the PC). Not yet tested in the game.
