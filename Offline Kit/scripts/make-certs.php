<?php
/*
 * Generates a private local certificate authority plus one server certificate
 * covering every hostname the game client calls. Uses PHP's openssl extension,
 * so no separate OpenSSL install is needed.
 *
 *   php make-certs.php <output-dir>
 *
 * Writes ca.crt, ca.key, server.crt, server.key. Existing files are kept, so
 * re-running setup does not invalidate a CA that Windows already trusts.
 */

$out = $argv[1] ?? (__DIR__ . '/../certs');
if (!is_dir($out) && !mkdir($out, 0700, true)) {
    fwrite(STDERR, "Cannot create $out\n");
    exit(1);
}
$out = realpath($out);

$hosts = [
    'ninjasage.test', '*.ninjasage.test',
    'clan.ninjasage.id', 'crew.ninjasage.id',
    'clan-dev.ninjasage.id', 'crew-dev.ninjasage.id',
    'localhost',
];

if (file_exists("$out/server.crt") && file_exists("$out/server.key") && file_exists("$out/ca.crt")) {
    echo "Certificates already exist in $out (delete the folder to regenerate).\n";
    exit(0);
}

// openssl needs a config file on Windows; write a minimal one with the SAN list.
$san = implode(',', array_merge(array_map(fn($h) => "DNS:$h", $hosts), ['IP:127.0.0.1']));
$cnf = <<<CNF
[ req ]
distinguished_name = dn
prompt = no
[ dn ]
CN = placeholder
[ v3_ca ]
basicConstraints = critical,CA:TRUE,pathlen:0
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
[ v3_server ]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = $san
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid,issuer
CNF;
$cnfFile = "$out/openssl.cnf";
file_put_contents($cnfFile, $cnf);
$base = ['config' => $cnfFile, 'digest_alg' => 'sha256'];

$keyOpts = $base + ['private_key_bits' => 2048, 'private_key_type' => OPENSSL_KEYTYPE_RSA];

// 1. Certificate authority (valid 10 years)
$caKey = openssl_pkey_new($keyOpts) or die("openssl_pkey_new failed: " . openssl_error_string() . "\n");
$caCsr = openssl_csr_new(['commonName' => 'Ninja Sage Offline Local CA', 'organizationName' => 'Ninja Sage Offline'], $caKey, $base);
$caCrt = openssl_csr_sign($caCsr, null, $caKey, 3650, $base + ['x509_extensions' => 'v3_ca'], random_int(1, PHP_INT_MAX));
if (!$caCrt) die("CA signing failed: " . openssl_error_string() . "\n");

// 2. Server certificate (825 days: the maximum most TLS stacks accept)
$srvKey = openssl_pkey_new($keyOpts);
$srvCsr = openssl_csr_new(['commonName' => 'ninjasage.test', 'organizationName' => 'Ninja Sage Offline'], $srvKey, $base);
$srvCrt = openssl_csr_sign($srvCsr, $caCrt, $caKey, 825, $base + ['x509_extensions' => 'v3_server'], random_int(1, PHP_INT_MAX));
if (!$srvCrt) die("Server signing failed: " . openssl_error_string() . "\n");

openssl_x509_export_to_file($caCrt, "$out/ca.crt");
openssl_pkey_export_to_file($caKey, "$out/ca.key", null, $base);
openssl_x509_export_to_file($srvCrt, "$out/server.crt");
openssl_pkey_export_to_file($srvKey, "$out/server.key", null, $base);
@unlink($cnfFile);

echo "Certificates written to $out\n";
