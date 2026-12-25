// Operator tool: writes one HTML report per domain to reports/.
import { mkdir, writeFile } from 'node:fs/promises';
import { isOptedOut } from './lib/config.js';
import { normalizeDomain } from './lib/domain.js';
import { scan } from './lib/scan.js';
import { standaloneReport } from './lib/render.js';

const args = process.argv.slice(2);
if (!args.length) { console.error('Usage: npm run report -- company.com [another.com ...]'); process.exit(1); }
await mkdir('reports', { recursive: true });
for (const [i, arg] of args.entries()) {
  const domain = normalizeDomain(arg);
  if (!domain) { console.error(`${arg}: not a valid domain`); process.exitCode = 1; continue; }
  if (isOptedOut(domain)) { console.error(`${domain}: opted out, skipped`); continue; }
  if (i) await new Promise((r) => setTimeout(r, 3000));
  try {
    const r = await scan(domain);
    const file = `reports/${domain}.html`;
    await writeFile(file, standaloneReport(r), { mode: 0o600 });
    console.log(`${domain}: ${r.grade ? `${r.grade} (${r.score})` : 'no score, too few checks finished'} -> ${file}`);
    if (r.checks.some((c) => c.sensitive)) console.log('  Possible live AI key found. Tell their security contact privately; do not use it in a sales email.');
  } catch (e) { console.error(`${domain}: ${e.message}`); process.exitCode = 1; }
}
