# Terminology

What the game and this repository call things, in English and in Simplified
Chinese. Documentation under [`docs/game/`](../README.md) uses these English
terms alongside the game's official Simplified Chinese localization so readers
can map each concept to the English identifier in code.

| File | What it names | Written |
| --- | --- | --- |
| [`game.md`](game.md) | the game's own concepts, where the build keeps each, the words easily confused, and the spellings not to use | by hand |
| [`mechcore.md`](mechcore.md) | this repository's own concepts: fights, recordings, pins | by hand |
| [`units.md`](units.md) | units | generated |
| [`technologies.md`](technologies.md) | each unit's technologies | generated |
| [`officers.md`](officers.md) | officers | generated |
| [`commander_skills.md`](commander_skills.md) | commander skills | generated |
| [`equipment.md`](equipment.md) | equipment | generated |
| [`blueprints.md`](blueprints.md) | blueprints | generated |
| [`energy_tower_skills.md`](energy_tower_skills.md) | energy tower skills | generated |
| [`maps.md`](maps.md) | maps | generated |

A generated table is the game's official English and Simplified Chinese
names, from the build's catalog under `mechpacks/packs/mechabellum/data/`, and
`mct pack terminology` writes it between its markers;
`mct pack terminology --check` fails when one is stale. A name the game gives
is never translated by hand.

A hand-written entry gives the English term, the Chinese one, where the
build keeps it, and what it means in a sentence. A meaning is a definition:
how a thing behaves and what its numbers are belong to `rules/` and
`catalogs/`, which carry their evidence. Its Chinese is the game's own wording where the game
shows one, marked `game`; otherwise it is this repository's choice, marked
`ours`, and one Chinese term stands for one English term. A new concept that
a discussion keeps needing a word for is added here rather than coined in
the discussion.
