# Seneca cel-animation direction — v0.4

The user supplied a 24.68-second robot motion clip and requested a less three-dimensional appearance with Studio Trigger/Pokémon-inspired animation while retaining Seneca's identity. The clip was inspected locally across its timeline. It is a motion reference only; no video pixels, character parts, sounds or assets are distributed in this build.

## Kept consistent

Original GLB geometry, ivory/gold palette, binocular head, amber eyes, sun emblem, two articulated legs, two feet and zero arms. Existing head/body/leg topology is retained. Earlier models and renderers remain in their original folders.

## New treatment

- Flat painted base and shadow tones, with stronger dark ink contours. Surface grain and physically shaded highlights are removed.
- A more frontal orthographic view reduces visible depth while the real rig can still turn and sit.
- Head/body springs have more follow-through. Support-related blend channels remain damped to avoid invalid foot contacts.
- Head-only squash/stretch is bounded to 7.5%; controlled roll follows the body's angular motion. No limbs are introduced or scaled.
- A quiet idle weight shift and clearer glances add life between purposeful actions.
- Teleporting uses a brief drawn stretch/pinch, disappearance, instant desktop relocation and eased reappearance. It uses animation time so Pause cannot race a wall-clock movement timer.

This is a real-time cel-rendered prototype using the existing 3D rig, not a claim of hand-drawn production animation or a completed multi-angle 2D animation asset library. The two named animation references guide broad visual/timing traits; no external studio artwork is included.
