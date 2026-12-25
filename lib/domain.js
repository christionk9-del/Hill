import { domainToASCII } from 'node:url';
import net from 'node:net';

const RESERVED = /(^|\.)(localhost|local|internal|intranet|lan|home|corp|test|example|invalid|onion|arpa)$/;

export function normalizeDomain(input) {
  if (typeof input !== 'string' || input.length > 2048) return null;
  let s = input.trim().toLowerCase();
  if (s.includes('@') && !s.includes('/')) s = s.split('@').pop();
  s = s.replace(/^[a-z][a-z0-9+.-]*:\/\//, '').split(/[/?#]/)[0].replace(/:\d+$/, '').replace(/\.$/, '');
  s = domainToASCII(s).replace(/^www\.(?=[^.]+\.)/, '');
  if (!s || s.length > 253 || net.isIP(s) || RESERVED.test(s)) return null;
  const labels = s.split('.');
  if (labels.length < 2 || !labels.every((l) => /^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$/.test(l))) return null;
  if (!/^([a-z]{2,63}|xn--[a-z0-9-]+)$/.test(labels.at(-1))) return null;
  return s;
}
