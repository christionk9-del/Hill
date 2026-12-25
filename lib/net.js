// Outbound HTTP for scanning addresses that strangers type in. Every hop is
// resolved here and refused unless all its addresses are public, so the scanner
// cannot be used to reach internal services (SSRF).
import http from 'node:http';
import https from 'node:https';
import dns from 'node:dns';
import net from 'node:net';
import { userAgent } from './config.js';

const blocked = new net.BlockList();
for (const [a, p] of [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8],
  ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.0.0.0', 24], ['192.0.2.0', 24], ['192.88.99.0', 24],
  ['192.168.0.0', 16], ['198.18.0.0', 15], ['198.51.100.0', 24], ['203.0.113.0', 24], ['224.0.0.0', 3]]) {
  blocked.addSubnet(a, p, 'ipv4');
}
for (const [a, p] of [['2001::', 23], ['2001:db8::', 32], ['2002::', 16], ['3fff::', 20]]) blocked.addSubnet(a, p, 'ipv6');
const globalV6 = new net.BlockList();
globalV6.addSubnet('2000::', 3, 'ipv6');

export function isPublicIp(ip) {
  const v = net.isIP(ip);
  if (v === 4) return !blocked.check(ip, 'ipv4');
  if (v === 6) return globalV6.check(ip, 'ipv6') && !blocked.check(ip, 'ipv6');
  return false;
}

const fail = (code, message = code) => Object.assign(new Error(message), { code });

// `overrides` exists for tests, which talk to loopback servers.
export function createClient({ lookup = dns.lookup, allowIp = isPublicIp, ports = {}, ca } = {}) {
  function safeLookup(host, options, cb) {
    lookup(host, { ...options, all: true }, (err, addrs) => {
      if (err) return cb(err);
      if (!addrs.length || !addrs.every((a) => allowIp(a.address))) return cb(fail('EBLOCKED', 'Address is not public'));
      return options.all ? cb(null, addrs) : cb(null, addrs[0].address, addrs[0].family);
    });
  }

  function get(rawUrl, { maxBytes = 1_000_000, timeout = 10_000 } = {}) {
    return new Promise((resolve, reject) => {
      const url = new URL(rawUrl);
      // An IP literal would skip the lookup above, so it is refused here.
      if (!['http:', 'https:'].includes(url.protocol) || url.port || url.username || url.password
        || net.isIP(url.hostname.replace(/^\[|\]$/g, ''))) return reject(fail('EBLOCKED', 'URL not allowed'));
      const secure = url.protocol === 'https:';
      let tls = null;
      const req = (secure ? https : http).request({
        hostname: url.hostname, path: url.pathname + url.search, port: ports[url.protocol], ca,
        lookup: safeLookup, agent: false,
        headers: { 'user-agent': userAgent(), accept: '*/*', 'accept-encoding': 'identity' },
      }, (res) => {
        if (secure) tls = { validTo: res.socket.getPeerCertificate().valid_to, protocol: res.socket.getProtocol() };
        const chunks = [];
        let size = 0;
        const finish = (truncated) => {
          clearTimeout(timer);
          const encoded = res.headers['content-encoding'] && res.headers['content-encoding'] !== 'identity';
          resolve({
            url: url.href, status: res.statusCode, headers: res.headers, tls,
            body: encoded ? '' : Buffer.concat(chunks).toString('utf8'), complete: !truncated && !encoded,
          });
        };
        res.on('data', (c) => {
          const room = maxBytes - size;
          chunks.push(c.subarray(0, room));
          size += c.length;
          if (size > maxBytes) { finish(true); req.destroy(); }
        });
        res.on('end', () => finish(false));
        res.on('error', reject);
      });
      const timer = setTimeout(() => req.destroy(fail('ETIMEDOUT', 'Timed out')), timeout);
      req.on('error', (e) => { clearTimeout(timer); reject(e); });
      req.end();
    });
  }

  async function follow(rawUrl, options) {
    let url = rawUrl;
    for (let hop = 0; hop < 6; hop++) {
      const res = await get(url, options);
      if (![301, 302, 303, 307, 308].includes(res.status) || !res.headers.location) return res;
      url = new URL(res.headers.location, url).href;
    }
    throw fail('EREDIRECTS', 'Too many redirects');
  }
  return { get, follow };
}
