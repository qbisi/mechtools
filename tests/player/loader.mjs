import { playerPaths } from '../../python/mct/assets/player_paths.mjs';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const TOOLS_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
export const ASSETS_SRC = join(TOOLS_ROOT, 'assets', 'mechabellum');
const { web, player: PLAYER_DIR, extracted: EXTRACTED_DIR } = playerPaths(TOOLS_ROOT);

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
  const units = join(web, 'tests', 'fixtures', 'reference', 'data', 'units.json');
  return JSON.parse(readFileSync(units, 'utf8'));
}
