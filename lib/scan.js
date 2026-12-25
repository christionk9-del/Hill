import { collect } from './collect.js';
import { evaluate } from './checks.js';

export async function scan(domain, deps) {
  const facts = await collect(domain, deps);
  const noDns = (r) => r.value === null || r.value?.length === 0;
  if (facts.site.home?.code === 'ENOTFOUND' && noDns(facts.mx) && noDns(facts.spf)) {
    throw Object.assign(new Error('Domain not found'), { code: 'NO_DOMAIN' });
  }
  return evaluate(facts);
}
