// mct supplies both paths. Direct Node invocations use the same config reader.
import { execFileSync } from 'node:child_process';
import { join, resolve } from 'node:path';

export function playerPaths(toolsRoot) {
  let { MECHBENCH_REPO: bench, MECHTOOLS_PLAYER_OUT: extracted } = process.env;
  if (!bench || !extracted) {
    const script = [
      'import json',
      'from mct import env',
      'print(json.dumps([str(env.mechbench_repo()), str(env.default_player_out())]))',
    ].join('\n');
    const defaults = JSON.parse(execFileSync('uv', [
      'run', '--no-project', '--python', '>=3.11', 'python', '-c', script,
    ], {
      env: { ...process.env, PYTHONPATH: join(toolsRoot, 'python') },
      encoding: 'utf8',
    }));
    bench ||= defaults[0];
    extracted ||= defaults[1];
  }
  return {
    web: resolve(bench, 'web'),
    player: resolve(bench, 'web', 'public', 'player'),
    extracted: resolve(extracted),
  };
}
