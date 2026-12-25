import { readFileSync } from 'node:fs';

const env = process.env;
export const config = {
  brand: env.BRAND_NAME || 'Outside View',
  contactEmail: env.CONTACT_EMAIL || '',
  bookingUrl: /^https:\/\//.test(env.BOOKING_URL || '') ? env.BOOKING_URL : '',
  publicUrl: (env.PUBLIC_URL || '').replace(/\/$/, ''),
  postalAddress: env.POSTAL_ADDRESS || '',
  port: Number(env.PORT) || 3000,
  trustProxy: env.TRUST_PROXY === '1',
  dataDir: env.DATA_DIR || new URL('../data', import.meta.url).pathname,
};

// Site owners can see who is calling and how to opt out.
export function userAgent() {
  const token = 'OutsideViewScanner/0.1';
  return config.publicUrl ? `${token} (+${config.publicUrl}/scanner)` : token;
}

// Read every time, so a new opt-out applies without a restart.
export function isOptedOut(domain, file = new URL('../opt-out.txt', import.meta.url)) {
  const list = readFileSync(file, 'utf8').split('\n')
    .map((l) => l.replace(/#.*/, '').trim().toLowerCase()).filter(Boolean);
  return list.some((d) => domain === d || domain.endsWith('.' + d));
}
