# 0003. Place the 21 candidates around our Sun by their depth in the habitable zone, and race a native and a Deneb build

- Status: Accepted (the recommendation)
- Area: Shortlist hero visual · Reversibility: hard · Call: product
- Date: 2026-12-08

## Context

The goal for the hero visual is a solar system of the most Earth-like planets with a 3D look, not pixel art, where clicking a planet opens its file, delivering immediate visual impact. The report must stay at least 75% built-in visuals with no page mainly Deneb, SVG or HTML. An earlier Earth-centred similarity target loses its meaning when tilted into 3D.

## Options

| Option | Tradeoff |
|---|---|
| **Race both, pick on screenshots** (chosen, recommended) | Lets visual quality be judged directly on real renders, at the cost of building two prototypes. |
| Native 2.5D only | All built-in and keyboard-reachable; flatter spheres and little control over which planet draws in front. |
| Deneb only | Shaded spheres, glow and true depth order; one custom visual, a possible 'mainly Deneb' reading and weaker keyboard access inside it. |

## Decision

Race both, pick on screenshots. Being stunned can only be judged by looking, and the native build is a safe floor whichever wins.

Prototype to settle it: In the initial prototype pass, build the hero twice on the real 21 planets at its planned size, once with stacked built-in scatter charts (helper-table orbits, background image for the Sun and zone band, highlight-dot spheres) and once in Deneb (Vega radial gradients, depth-sorted). Both must cross-filter the planet file on click. Screenshot both at 1920 x 1080 to compare them side by side. If neither renders by Wednesday 9 Dec evening, fall back to a flat single-layer native scatter of the same mapping.

## Consequences

- Mapping: each planet's HZPosition (0 hot edge, 1 cold edge, log starlight) is placed at r = r_in x (r_out / r_in)^HZPosition AU in the Sun's zone, with r_in = sqrt(1 / 1.107) and r_out = sqrt(1 / 0.356) from RefSolarSystem; this puts Earth and Mars on their real orbits. Venus, Earth and Mars are drawn as references behind the Sun.
- Planet size is radius relative to Earth. The hero encodes the four verdict tiers so it tells the Shortlist story without text: Observe now as accent-coloured shaded spheres with a halo ring, Re-measure first as plain spheres, Measure its size first as dashed outlines (size estimated from mass), Hold as grey spheres struck through; any range line turns amber where it crosses a limit. Every fallback keeps a shape per tier. A legend names each tier with its shape.
- Each planet's starlight range draws as a line along its radius; a starlight error of 0 draws no line and the planet file says range unknown.
- Rank fans out from the front of the tilted orbit, alternating right and left: rank 1 at the front centre, ranks 20 and 21 at the back, so the first targets sit nearest the viewer.
- A visible label says the planets each orbit their own star and are shown where they would sit in our Sun's zone, and that distance from the Sun is not distance from Earth.
- Keyboard users select planets through the native ranked table, which drives the same planet file.
- Planets are plain shaded spheres coloured by data, never textured to look like real worlds.
- The earlier Earth-centred (u, v) similarity target concept is not built.
- Outcome: on 9 Dec 2026 the Deneb build was chosen from the rendered screenshots, and the native build was removed with its layers, its background images and the script that drew them.
- Superseded by 0009 on 9 Dec 2026: the hero leaves the Shortlist, which ranks the 21 in one built-in table with range bars.
