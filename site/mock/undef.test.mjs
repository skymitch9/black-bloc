// The undefined-name check (site/mock/undef.mjs) against its own fixtures.
//   node site/mock/undef.test.mjs
// Exits 0 when every fixture matched, 1 with a list of what did not.

import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const REPO = fileURLToPath(new URL('../..', import.meta.url));
const run = (...files) => {
  const done = spawnSync(process.execPath, ['site/mock/undef.mjs', ...files], { cwd: REPO, encoding: 'utf8' });
  return { code: done.status, out: done.stdout + done.stderr };
};

const failures = [];
const is = (where, found, wanted) => {
  if (JSON.stringify(found) !== JSON.stringify(wanted)) {
    failures.push(`${where}: is ${JSON.stringify(found)}, not ${JSON.stringify(wanted)}`);
  }
};

const DIR = 'site/mock/fixtures/undef';
const good = run(`${DIR}/good.js`, `${DIR}/shared.js`, `${DIR}/more.js`);
is('every name in the good fixture resolves', good.code, 0);
is('the good fixture reports nothing', good.out.includes('is not'), false);

const empty = mkdtempSync(join(tmpdir(), 'undef-empty-'));
const none = run(empty);
rmSync(empty, { recursive: true });
is('a folder with no scripts is a check that did not run', none.code, 2);

const bad = run(`${DIR}/bad.js`);
is('the bad fixture fails', bad.code, 1);
const lines = bad.out.split('\n').filter((line) => line.startsWith('  ')).map((line) => line.trim());
is('the bad fixture names each file, line, column and name', lines, [
  `${DIR}/bad.js:5:28  'foldout' is not defined`,
  `${DIR}/bad.js:11:23  'scoped' is not defined`,
  `${DIR}/bad.js:17:1  'innerOnly' is not defined`,
  `${DIR}/bad.js:19:25  'missingShort' is not defined`,
  `${DIR}/bad.js:20:34  'notThere' is not defined`,
  `${DIR}/bad.js:23:1  'undeclared' is not defined`,
  `${DIR}/bad.js:1:18  'gone' is not exported by './shared.js'`,
  `${DIR}/bad.js:2:10  'anything' is imported from './nowhere.js', which does not exist`,
]);

if (failures.length) {
  console.error('undef: not ok');
  for (const said of failures) console.error(`  - ${said}`);
  console.error(bad.out);
  process.exit(1);
}
console.log('undef: ok - the bad fixture is caught line by line, the good fixture is clean');
