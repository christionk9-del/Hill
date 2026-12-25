import { readFileSync } from 'node:fs';
import { config } from './config.js';
import { CATEGORIES } from './checks.js';

export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const LABEL = { pass: 'In place', warn: 'Partial', fail: 'Gap', info: 'Noted', unknown: 'Not known' };
const SUMMARY = {
  A: 'Strong from the outside.', B: 'Mostly in place, with some gaps.', C: 'Several public defences are missing.',
  D: 'Important public defences are missing.', F: 'Most of the public defences we check are missing.',
};

// Fix steps are left out of the HTML entirely until `full` is set.
export function reportHtml(r, { full = false } = {}) {
  const gaps = r.checks.filter((c) => c.status === 'fail' || c.status === 'warn')
    .sort((a, b) => Boolean(b.sensitive) - Boolean(a.sensitive) || b.weight * (b.status === 'fail' ? 2 : 1) - a.weight * (a.status === 'fail' ? 2 : 1));
  const partial = r.score !== null && r.coverage < 1 ? ` Based on ${Math.round(r.coverage * 100)}% of the scored checks, because some could not be completed.` : '';
  const row = (c) => `<li class="check ${c.status}"><span class="mark">${LABEL[c.status]}</span><div><h4>${esc(c.title)}</h4><p>${esc(c.detail)}</p>${c.why ? `<p class="why">${esc(c.why)}</p>` : ''}${c.weight ? '' : '<p class="why">Not part of the score.</p>'}</div></li>`;
  return `<header class="verdict"><div class="grade g${r.grade || 'none'}">${r.grade || '?'}</div><div>
<h2>${esc(r.domain)}</h2>
<p class="big">${r.grade ? `${r.score} out of 100. ${SUMMARY[r.grade]}` : 'Too few checks finished to give a fair score.'}</p>
<p class="small">Scanned ${esc(r.scannedAt.slice(0, 16).replace('T', ' '))} UTC.${partial}${r.finalHost && r.finalHost.replace(/^www\./, '') !== r.domain ? ` The website redirects to ${esc(r.finalHost)}, so the website results describe that site.` : ''}</p></div></header>
<p class="limits">This grade covers public settings only. It does not mean the company can or cannot be hacked, and it cannot show staff training, multi-factor login, monitoring or how internal AI tools are secured.</p>
${full && gaps.length ? `<section class="fixes"><h3>What to fix first</h3><ol>${gaps.map((c) => `<li><strong>${esc(c.title)}</strong><p>${esc(c.fix)}</p></li>`).join('')}</ol></section>` : ''}
${Object.entries(CATEGORIES).map(([id, name]) => {
    const list = r.checks.filter((c) => c.category === id);
    return list.length ? `<section><h3>${name}</h3><ul class="checks">${list.map(row).join('')}</ul></section>` : '';
  }).join('')}`;
}

export function contactHtml() {
  const links = [
    config.bookingUrl && `<a class="button" href="${esc(config.bookingUrl)}">Book a call</a>`,
    config.contactEmail && `<a href="mailto:${esc(config.contactEmail)}">${esc(config.contactEmail)}</a>`,
  ].filter(Boolean);
  return links.length ? `<section class="contact"><h3>Talk it through</h3><p>We can test what this scan cannot see, with your written permission.</p><p>${links.join(' ')}</p></section>` : '';
}

export function pageHtml({ title, body, script = '', inlineCss = false }) {
  const css = inlineCss ? `<style>${readFileSync(new URL('../public/style.css', import.meta.url), 'utf8')}</style>` : '<link rel="stylesheet" href="/style.css">';
  const nav = inlineCss ? `<span class="brand">${esc(config.brand)}</span>` : `<a class="brand" href="/">${esc(config.brand)}</a><a href="/scanner">How we scan</a>`;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(title)}</title>${css}</head><body><nav>${nav}</nav><main>${body}</main>${script}</body></html>`;
}

export const homePage = () => pageHtml({
  title: `${config.brand}: free check of your defences against AI-assisted attacks`,
  body: `<section class="hero"><h1>See what an AI-assisted attacker can see about your company</h1>
<p class="lede">A free check of your public email, website and AI footprint. It reads only what you already publish and touches nothing private.</p>
<form id="scan"><label for="domain">Company website</label><div class="field"><input id="domain" name="domain" placeholder="yourcompany.com" autocomplete="url" autocapitalize="none" spellcheck="false" required><button>Run free scan</button></div><p id="status" role="status"></p></form></section>
<div id="report" tabindex="-1"></div>
<form id="unlock" hidden><h3>Get the fix list</h3><p>Enter your work email to see what to fix first and how.</p>
<label for="email">Work email</label><div class="field"><input id="email" name="email" type="email" autocomplete="email" required><button>Show the fix list</button></div>
<label class="tick"><input type="checkbox" name="marketing"> You may email me about security services. Optional.</label>
<p class="small">We save your email, the domain, its score and the time. <a href="/scanner#privacy">Privacy</a></p><p id="unlock-status" role="status"></p></form>`,
  script: '<script src="/app.js" defer></script>',
});

export const scannerPage = () => pageHtml({
  title: `How ${config.brand} scans`,
  body: `<article class="prose"><h1>How we scan</h1>
<p>We read public information about a domain, the same way a mail server, browser or search engine does.</p>
<h2>What we request</h2><ul><li>Public DNS records.</li><li>The home page, robots.txt and security.txt. We also try the www address if the first one does not load.</li><li>Public certificate logs, through crt.sh. We do not visit the systems listed there.</li></ul>
<h2>What we never do</h2><ul><li>Log in, guess passwords or submit forms.</li><li>Scan ports or search for hidden files.</li><li>Send attack code or test for flaws.</li><li>Message chat assistants.</li><li>Try any key or credential we come across.</li></ul>
<p>Our requests identify themselves as OutsideViewScanner. If robots.txt asks automated visitors to stay off the home page, we do not load it.</p>
<h2 id="opt-out">Opt out</h2><p>${config.contactEmail ? `Email <a href="mailto:${esc(config.contactEmail)}">${esc(config.contactEmail)}</a> from an address at your domain and we will stop scanning it. ` : ''}You can also block us in robots.txt:</p><pre>User-agent: OutsideViewScanner
Disallow: /</pre><p>That stops website checks. DNS records and certificate logs are public and need a request to us.</p>
<h2 id="privacy">Privacy</h2><p>If you ask for the fix list, we save your email address, the domain, its score, the time and whether you agreed to marketing. We use it to follow up on your request, and for marketing only if you ticked the box.${config.contactEmail ? ` To see or delete it, email ${esc(config.contactEmail)}.` : ''}</p>
<p>Scan results are kept in memory for up to six hours.</p>${config.postalAddress ? `<p>${esc(config.postalAddress)}</p>` : ''}</article>`,
});

export const standaloneReport = (r) => pageHtml({
  title: `Public security check: ${r.domain}`, inlineCss: true,
  body: `<div id="report">${reportHtml(r, { full: true })}</div><section class="contact"><h3>How this was made</h3><p>${esc(config.brand)} prepared this without being asked by ${esc(r.domain)}, using only public DNS records, public certificate logs and ordinary page requests. Nothing was tested, logged into or attacked.</p>${config.publicUrl ? `<p><a href="${esc(config.publicUrl)}/scanner">How we scan and how to opt out</a></p>` : ''}</section>${contactHtml()}`,
});
