'use strict';
/*
 * Offline gateway for the Ninja Sage private server.
 *
 * The game client is hard-wired to call:
 *   https://ninjasage.test/...        (AMF gateway, game_data, skills, enemies)
 *   https://clan.ninjasage.id/...     (clan API)
 *   https://crew.ninjasage.id/...     (crew API)
 *
 * Setup points those hostnames at 127.0.0.1 (hosts file). This script listens on
 * 443 (HTTPS, using the locally generated certificate) and 80 (HTTP) and forwards
 * every request to the Laravel app (php artisan serve) on 127.0.0.1:PHP_PORT.
 * Clan/crew hostnames get their /clan or /crew route prefix added when missing.
 *
 * No npm dependencies: only Node built-ins.
 */
const fs = require('fs');
const path = require('path');
const http = require('http');
const https = require('https');

const KIT_DIR = path.resolve(__dirname, '..');
const CERT_DIR = process.env.CERT_DIR || path.join(KIT_DIR, 'certs');
const PHP_HOST = '127.0.0.1';
const PHP_PORT = parseInt(process.env.PHP_PORT || '8000', 10);
const HTTPS_PORT = parseInt(process.env.HTTPS_PORT || '443', 10);
const HTTP_PORT = parseInt(process.env.HTTP_PORT || '80', 10);
const BIND = process.env.BIND || '127.0.0.1';

const CROSSDOMAIN = `<?xml version="1.0"?>
<!DOCTYPE cross-domain-policy SYSTEM "http://www.adobe.com/xml/dtds/cross-domain-policy.dtd">
<cross-domain-policy>
  <allow-access-from domain="*" to-ports="*" secure="false"/>
  <allow-http-request-headers-from domain="*" headers="*" secure="false"/>
</cross-domain-policy>`;

function log(...a) {
  console.log(new Date().toISOString().slice(11, 19), ...a);
}

function rewritePath(host, url) {
  const h = (host || '').split(':')[0].toLowerCase();
  for (const svc of ['clan', 'crew']) {
    if (h === `${svc}.ninjasage.id` || h === `${svc}-dev.ninjasage.id`) {
      if (url !== `/${svc}` && !url.startsWith(`/${svc}/`) && !url.startsWith('/crossdomain.xml')) {
        return `/${svc}${url.startsWith('/') ? '' : '/'}${url}`;
      }
    }
  }
  return url;
}

function handler(scheme) {
  return (req, res) => {
    if (req.url === '/crossdomain.xml') {
      res.writeHead(200, { 'Content-Type': 'text/xml' });
      return res.end(CROSSDOMAIN);
    }
    const target = rewritePath(req.headers.host, req.url);
    const headers = { ...req.headers };
    headers['x-forwarded-proto'] = scheme;
    headers['x-forwarded-host'] = req.headers.host || '';
    headers['x-forwarded-for'] = req.socket.remoteAddress || '127.0.0.1';

    const upstream = http.request(
      { host: PHP_HOST, port: PHP_PORT, method: req.method, path: target, headers },
      (up) => {
        res.writeHead(up.statusCode || 502, up.headers);
        up.pipe(res);
        if (process.env.GATEWAY_VERBOSE) log(scheme, req.method, req.headers.host, req.url, '->', target, up.statusCode);
      }
    );
    upstream.setTimeout(120000, () => upstream.destroy(new Error('upstream timeout')));
    upstream.on('error', (err) => {
      log('upstream error', req.method, req.url, err.message);
      if (!res.headersSent) res.writeHead(502, { 'Content-Type': 'text/plain' });
      res.end('Game server is not reachable (is PHP running?)');
    });
    req.pipe(upstream);
  };
}

function start() {
  const keyFile = path.join(CERT_DIR, 'server.key');
  const crtFile = path.join(CERT_DIR, 'server.crt');
  if (!fs.existsSync(keyFile) || !fs.existsSync(crtFile)) {
    console.error(`Certificates not found in ${CERT_DIR}. Run Setup first.`);
    process.exit(1);
  }
  const tls = { key: fs.readFileSync(keyFile), cert: fs.readFileSync(crtFile) };

  const onErr = (name, port) => (err) => {
    if (err.code === 'EADDRINUSE') {
      console.error(`${name}: port ${port} is already in use. Close the program using it (IIS, Skype, another web server, Laragon...) and try again.`);
    } else if (err.code === 'EACCES') {
      console.error(`${name}: no permission to use port ${port}. Run as administrator.`);
    } else {
      console.error(`${name}:`, err.message);
    }
    process.exit(1);
  };

  https.createServer(tls, handler('https'))
    .on('error', onErr('HTTPS', HTTPS_PORT))
    .listen(HTTPS_PORT, BIND, () => log(`HTTPS gateway on ${BIND}:${HTTPS_PORT} -> PHP ${PHP_HOST}:${PHP_PORT}`));

  http.createServer(handler('http'))
    .on('error', onErr('HTTP', HTTP_PORT))
    .listen(HTTP_PORT, BIND, () => log(`HTTP gateway on ${BIND}:${HTTP_PORT} -> PHP ${PHP_HOST}:${PHP_PORT}`));
}

if (require.main === module) start();
module.exports = { rewritePath };
