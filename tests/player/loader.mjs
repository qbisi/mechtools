import { existsSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const TOOLS_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
export const ASSETS_SRC = join(TOOLS_ROOT, 'assets', 'mechabellum');
export const GAME_VERSION = readFileSync(join(TOOLS_ROOT, 'docs', 'game', 'GAME_VERSION'), 'utf8').trim();

function findDataRoot() {
  if (process.env.MECHCORE_DATA_ROOT) return resolve(process.env.MECHCORE_DATA_ROOT);
  const sibling = resolve(TOOLS_ROOT, '..', 'mechcore');
  if (existsSync(join(sibling, 'apps', 'mechbench', 'web', 'public', 'player'))) return sibling;
  let cur = process.cwd();
  while (true) {
    if (existsSync(join(cur, 'apps', 'mechbench', 'web', 'public', 'player'))) return cur;
    const parent = dirname(cur);
    if (parent === cur) break;
    cur = parent;
  }
  throw new Error('Cannot locate mechcore/apps/mechbench; set MECHCORE_DATA_ROOT');
}

export const DATA_ROOT = findDataRoot();
export const PLAYER_DIR = join(DATA_ROOT, 'apps', 'mechbench', 'web', 'public', 'player');
export const EXTRACTED_DIR = process.env.MECHTOOLS_PLAYER_OUT
  ? resolve(process.env.MECHTOOLS_PLAYER_OUT)
  : join(DATA_ROOT, 'work', 'player', GAME_VERSION);

export function source(name) {
  if (name === 'sprites') {
    const base = readFileSync(join(PLAYER_DIR, 'sprites.js'), 'utf8');
    const pack = readFileSync(join(ASSETS_SRC, 'sprites-mechabellum.js'), 'utf8');
    return `${base}\n${pack}`;
  }
  for (const dir of [EXTRACTED_DIR, ASSETS_SRC, PLAYER_DIR]) {
    const candidate = join(dir, `${name}.js`);
    if (existsSync(candidate)) {
      return readFileSync(candidate, 'utf8');
    }
  }
  throw new Error(`Missing player script ${name}.js in ${EXTRACTED_DIR}, ${ASSETS_SRC}, or ${PLAYER_DIR}`);
}

export function mechabellumManifestJson() {
  const visuals = JSON.parse(readFileSync(join(ASSETS_SRC, 'visuals.json'), 'utf8'));
  return JSON.stringify({ schema_version: 1, visuals });
}

export function referenceUnitsCatalog() {
  const candidates = [
    join(DATA_ROOT, 'apps', 'mechbench', 'web', 'tests', 'fixtures', 'reference', 'data', 'units.json'),
    join(DATA_ROOT, 'packs', 'reference', 'data', 'units.json'),
  ];
  for (const candidate of candidates) {
    if (existsSync(candidate)) {
      return JSON.parse(readFileSync(candidate, 'utf8'));
    }
  }
  throw new Error('Missing reference pack units.json fixture');
}
