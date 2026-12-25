// Turns collected facts into findings. "unknown" never costs points: a blocked
// or failed request is not evidence of a weakness.
import { isCertError } from './collect.js';

export const CATEGORIES = {
  identity: 'Impersonation and AI-written phishing',
  website: 'Website defences',
  ai: 'Visible AI footprint',
  readiness: 'Readiness',
};
const SHARE = { pass: 1, warn: 0.5, fail: 0 };

const WIDGETS = {
  Intercom: /widget\.intercom\.io|js\.intercomcdn\.com/i, Drift: /js\.driftt\.com/i,
  Tidio: /code\.tidio\.co/i, Zendesk: /static\.zdassets\.com/i, HubSpot: /js\.usemessages\.com/i,
  Botpress: /cdn\.botpress\.cloud/i, Voiceflow: /cdn\.voiceflow\.com/i, Chatbase: /chatbase\.co\/embed/i,
  Crisp: /client\.crisp\.chat/i, LiveChat: /cdn\.livechatinc\.com/i, Ada: /static\.ada\.support/i,
};
const KEYS = {
  Anthropic: /\bsk-ant-[a-z0-9]+-[A-Za-z0-9_-]{40,}/, OpenAI: /\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}T3BlbkFJ[A-Za-z0-9_-]{20,}/,
  'Hugging Face': /\bhf_[A-Za-z0-9]{34}\b/, Groq: /\bgsk_[A-Za-z0-9]{52}\b/,
};
const AI_BOTS = ['GPTBot', 'ClaudeBot', 'Google-Extended', 'CCBot', 'PerplexityBot'];
const AI_HOST = /^(ai|chat|chatbot|bot|gpt|llm|copilot|assistant|genai|ml)[.-]|[.-](ai|chatbot|gpt|llm|copilot|genai)[.-]/;
const TEST_HOST = /(^|[.-])(dev|staging|stage|test|uat|sandbox|demo)\d*[.-]/;

const tag = (record, name) => record.match(new RegExp(`(?:^|;)\\s*${name}\\s*=\\s*([^;\\s]+)`, 'i'))?.[1].toLowerCase();

export function evaluate(f, now = Date.now()) {
  const checks = [];
  const add = (id, category, weight, title, why, fix, [status, detail, extra = {}]) =>
    checks.push({ id, category, weight, title, why, fix, status, detail, ...extra });
  const unknown = (detail) => ['unknown', detail];
  const s = f.site;

  add('dmarc', 'identity', 30, 'Fake email blocking (DMARC)',
    'AI makes convincing emails cheap to write. DMARC tells other mail systems what to do with email that falsely uses your exact domain.',
    'Publish a DMARC record with reporting on, use the reports to find every legitimate sender, then move the policy to quarantine and finally reject.',
    (() => {
      if (f.dmarc.error) return unknown('The DNS lookup did not complete.');
      const v = f.dmarc.value;
      if (!v) return ['fail', 'No DMARC record was found.'];
      if (v.records.length > 1) return ['fail', 'More than one DMARC record exists, so receivers ignore them all.'];
      const r = v.records[0];
      const p = (v.inherited && tag(r, 'sp')) || tag(r, 'p');
      const pct = tag(r, 'pct');
      if (tag(r, 't') === 'y' || (pct !== undefined && Number(pct) < 100)) return ['warn', `The policy is "${p || 'none'}", but it is in testing or covers only part of your mail.`];
      if (p === 'reject') return ['pass', 'The policy tells receivers to reject fake email.'];
      if (p === 'quarantine') return ['pass', 'The policy tells receivers to treat fake email as suspicious.'];
      return ['fail', 'DMARC is in monitoring mode, so it does not ask receivers to block fake email.'];
    })());

  add('spf', 'identity', 15, 'Approved email senders (SPF)',
    'SPF lists the servers allowed to send mail for your domain. DMARC builds on it.',
    'Publish exactly one SPF record that lists your real mail services and ends in ~all or -all.',
    (() => {
      if (f.spf.error) return unknown('The DNS lookup did not complete.');
      const r = f.spf.value;
      if (!r.length) return ['fail', 'No SPF record was found.'];
      if (r.length > 1) return ['fail', 'More than one SPF record exists, which makes SPF fail with an error.'];
      const q = r[0].match(/\s([-~?+]?)all(?:\s|$)/i);
      if (!q) return ['warn', 'The SPF record does not say what to do with unlisted senders.'];
      if (q[1] === '-' || q[1] === '~') return ['pass', `One SPF record was found, ending in ${q[1]}all.`];
      if (q[1] === '?') return ['warn', 'The SPF record is neutral about unlisted senders.'];
      return ['fail', 'The SPF record approves every server on the internet.'];
    })());

  if (f.mx.value?.some((m) => m.exchange && m.exchange !== '.')) {
    add('mta-sts', 'identity', 5, 'Encrypted mail delivery (MTA-STS)',
      'MTA-STS asks other mail servers to refuse unencrypted or misdirected delivery to you.',
      'Publish an MTA-STS policy in testing mode, check the reports, then enforce it.',
      f.mtaSts.error ? unknown('The DNS lookup did not complete.')
        : f.mtaSts.value?.some((t) => /^v=STSv1/i.test(t)) ? ['pass', 'An MTA-STS record is published.']
          : ['fail', 'No MTA-STS record was found.']);
  }

  const home = s.home?.value;
  const homeCode = s.home?.error || s.home?.code;
  const readable = home && home.status < 400 && home.url.startsWith('https:');
  const cannotRead = s.declined ? 'The site asks automated visitors not to load its home page, so we did not.'
    : home ? `The home page answered our scanner with status ${home.status}, so its settings could not be read.`
      : 'The home page could not be loaded by our scanner.';

  add('https', 'website', 10, 'Valid HTTPS certificate',
    'Cloned websites are easy to produce. A valid certificate lets visitors know they reached the real domain.',
    'Install a trusted certificate that covers this domain and renew it automatically.',
    (() => {
      if (isCertError(homeCode)) return ['fail', 'Browsers would not trust the certificate served for this domain.'];
      if (!home?.tls) return unknown(cannotRead);
      const days = Math.floor((Date.parse(home.tls.validTo) - now) / 864e5);
      return days < 7 ? ['warn', `The certificate is valid but expires in ${days} days.`] : ['pass', `The certificate is valid for another ${days} days.`];
    })());

  add('redirect', 'website', 5, 'Automatic move to HTTPS',
    'Visitors who type your address without https should be moved to the encrypted site.',
    'Redirect all http requests to https.',
    (() => {
      const r = s.plain?.value;
      if (!r) return s.plain?.error === 'ECONNREFUSED' && home ? ['pass', 'The site does not accept unencrypted connections.'] : unknown(s.declined ? cannotRead : 'The unencrypted address could not be loaded.');
      if (r.status >= 300 && r.status < 400) {
        let to = ''; try { to = new URL(r.headers.location, r.url).protocol; } catch { /* no usable target */ }
        return to === 'https:' ? ['pass', 'Unencrypted visits are redirected to HTTPS.'] : ['warn', 'The first redirect goes to another unencrypted address.'];
      }
      return r.status < 300 ? ['fail', 'The site loads without encryption.'] : unknown('The unencrypted address did not give a usable answer.');
    })());

  const h = home?.headers || {};
  const csp = [].concat(h['content-security-policy'] || []).join('; ');
  add('hsts', 'website', 5, 'HTTPS always enforced (HSTS)',
    'HSTS makes browsers refuse unencrypted connections to your site after the first visit.',
    'Send a Strict-Transport-Security header, starting with a short max-age and raising it to a year.',
    !readable ? unknown(cannotRead) : (() => {
      const age = Number(String(h['strict-transport-security'] || '').match(/max-age\s*=\s*"?(\d+)/i)?.[1] || 0);
      return age >= 15552000 ? ['pass', 'HSTS is on.'] : age > 0 ? ['warn', 'HSTS is on, but for less than six months.'] : ['fail', 'HSTS is not on.'];
    })());

  add('csp', 'website', 10, 'Limits on injected scripts (CSP)',
    'AI tools help attackers find and exploit website flaws faster. A content security policy limits the damage of an injected script.',
    'Start a Content-Security-Policy in report-only mode, fix what it reports, then enforce it with nonces instead of unsafe-inline.',
    !readable ? unknown(cannotRead) : (() => {
      const scripts = csp.match(/(?:^|;)\s*script-src\s([^;]*)/i)?.[1] ?? csp.match(/(?:^|;)\s*default-src\s([^;]*)/i)?.[1];
      if (!scripts) return ['fail', csp ? 'A policy exists, but it does not limit scripts.' : 'No enforced content security policy was found.'];
      const loose = /(^|\s)(\*|https?:)(\s|$)/.test(scripts) || /'unsafe-inline'/i.test(scripts);
      return loose && !/'(nonce-|sha\d+-|strict-dynamic)/i.test(scripts) ? ['warn', 'A policy exists, but it still allows broad or inline scripts.'] : ['pass', 'A policy limits which scripts can run.'];
    })());

  add('framing', 'website', 5, 'Protection from hidden framing',
    'Without this, another site can load your pages inside its own and trick people into clicking.',
    'Add frame-ancestors to your content security policy.',
    !readable ? unknown(cannotRead)
      : /frame-ancestors/i.test(csp) || /^(deny|sameorigin)/i.test(h['x-frame-options'] || '') ? ['pass', 'The site restricts who can frame it.'] : ['fail', 'Other sites can frame this page.']);

  if (readable && home.body) {
    const vendors = Object.keys(KEYS).filter((k) => KEYS[k].test(home.body));
    if (vendors.length) {
      add('ai-key', 'ai', 0, 'AI service key in the page source',
        'Anyone who views the page could copy the key, run up charges, and possibly reach data tied to the account.',
        'Revoke the key now, move AI calls to your server, and check the account for unexpected use.',
        ['fail', `Text matching the format of a secret key was found (${vendors.join(', ')}). We did not test, store or use it.`, { sensitive: true }]);
    }
    const found = Object.keys(WIDGETS).filter((k) => WIDGETS[k].test(home.body));
    add('chat', 'ai', 0, 'Chat assistant',
      'If a chat assistant uses AI, visitors can try to talk it out of its rules. That cannot be judged from outside, and we did not message it.',
      'With permission, test any AI assistant for prompt injection, data leaks and actions it should not take.',
      ['info', found.length ? `Chat software found on the home page: ${found.join(', ')}.` : 'No common chat software was found in the home page source.']);
  } else add('chat', 'ai', 0, 'Chat assistant', '', '', unknown(cannotRead));

  if (s.robotsTxt) {
    const named = AI_BOTS.filter((b) => new RegExp(`^\\s*user-agent\\s*:\\s*${b}\\s*(#|$)`, 'im').test(s.robotsTxt));
    add('ai-bots', 'ai', 0, 'Rules for AI crawlers',
      'This is a business choice about how AI companies use your content, not a security control.',
      'Decide which AI crawlers you welcome and say so in robots.txt.',
      ['info', named.length ? `robots.txt has rules for ${named.join(', ')}.` : 'robots.txt does not mention the main AI crawlers.']);
  }

  if (f.names.value) {
    const ai = f.names.value.filter((n) => AI_HOST.test(n)), test = f.names.value.filter((n) => TEST_HOST.test(n));
    add('names', 'ai', 0, 'Systems visible in public certificate logs',
      'Attackers can automate this lookup to build a target list. A listed name may no longer be in use, and we did not visit any of them.',
      'Review the list, retire what you do not need, and put test systems behind a login or VPN.',
      ['info', `${f.names.value.length} names are listed. ${ai.length} look AI-related and ${test.length} look like test systems.`]);
  } else add('names', 'ai', 0, 'Systems visible in public certificate logs', '', '', unknown('The public certificate log did not answer in time.'));

  add('security-txt', 'readiness', 5, 'A way to report security problems',
    'A security.txt file tells a well-meaning finder who to contact.',
    'Publish /.well-known/security.txt with a monitored contact and an expiry date.',
    (() => {
      const r = s.security?.value;
      if (!r) return unknown(s.declined ? cannotRead : 'The file could not be requested.');
      if (r.status === 200 && /^contact:\s*\S+/im.test(r.body)) return ['pass', 'A security contact is published.'];
      return r.status === 200 || r.status === 404 || r.status === 410 ? ['fail', 'No security.txt file was found.'] : unknown(`The request returned status ${r.status}.`);
    })());

  add('caa', 'readiness', 5, 'Control over who issues your certificates (CAA)',
    'CAA limits which companies may issue certificates for your domain.',
    'Publish a CAA record naming only the certificate providers you use.',
    f.caa.error ? unknown('The DNS lookup did not complete.')
      : f.caa.value?.length ? ['pass', 'A CAA record is published.'] : ['fail', 'No CAA record was found on this domain.']);

  return { domain: f.domain, finalHost: home ? new URL(home.url).hostname : null, scannedAt: new Date(now).toISOString(), ...score(checks), checks };
}

export function score(checks) {
  const total = checks.reduce((n, c) => n + c.weight, 0);
  const known = checks.filter((c) => c.status in SHARE);
  const possible = known.reduce((n, c) => n + c.weight, 0);
  const coverage = total ? possible / total : 0;
  if (coverage < 0.6) return { score: null, grade: null, coverage };
  let value = Math.round(100 * known.reduce((n, c) => n + c.weight * SHARE[c.status], 0) / possible);
  if (checks.some((c) => c.sensitive)) value = Math.min(value, 40);
  return { score: value, grade: value >= 85 ? 'A' : value >= 70 ? 'B' : value >= 55 ? 'C' : value >= 40 ? 'D' : 'F', coverage };
}

// Anyone can type any domain into the website, so a possible live secret is
// never described there; only the operator's own report names it.
export function publicView(result) {
  return {
    ...result,
    checks: result.checks.map((c) => (c.sensitive ? {
      ...c, title: 'One finding withheld', detail: 'This result is only shared with the company itself. Contact us from a company email address.',
      why: 'This page can be opened by anyone, so some results are kept private.', fix: 'Contact us to receive it.',
    } : c)),
  };
}
