#!/usr/bin/env python3
"""Write a TSV manifest of the exact committed client and game data bytes."""

import argparse
import csv
import hashlib
from pathlib import PurePosixPath
import subprocess
import sys

CLIENT = "Custom Client/NS Custom Client V1/"
SERVER = "Database/Laragon/ninjasage/"
SCOPES = {
    CLIENT: "client",
    SERVER + "public/game_data/": "public_game_data",
    SERVER + "public/static/lib/": "static_library",
    SERVER + "bindata/": "bindata",
    SERVER + "storage/app/private/game_data/": "private_game_data",
}


def git(*args):
    return subprocess.check_output(("git", *args))


def inventory(revision, writer):
    commit = git("rev-parse", "--verify", revision + "^{commit}").strip().decode()
    records = git("ls-tree", "-rz", commit, "--", *SCOPES).split(b"\0")
    writer.writerow(("commit", "scope", "extension", "bytes", "sha256", "git_blob", "path"))
    with subprocess.Popen(
        ("git", "cat-file", "--batch"),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as blobs:
        for record in filter(None, records):
            metadata, raw_path = record.split(b"\t", 1)
            _, object_type, oid = metadata.split()
            if object_type != b"blob":
                raise ValueError(f"Expected a blob for {raw_path!r}")
            path = raw_path.decode("utf-8")
            scope = next(value for prefix, value in SCOPES.items() if path.startswith(prefix))
            blobs.stdin.write(oid + b"\n")
            blobs.stdin.flush()
            blob_oid, blob_type, raw_size = blobs.stdout.readline().strip().split()
            if (blob_oid, blob_type) != (oid, b"blob"):
                raise ValueError(f"Unexpected Git object for {path}")
            size = int(raw_size)
            contents = blobs.stdout.read(size)
            if len(contents) != size or blobs.stdout.read(1) != b"\n":
                raise ValueError(f"Incomplete Git object for {path}")
            writer.writerow((
                commit, scope, PurePosixPath(path).suffix.lower(), size,
                hashlib.sha256(contents).hexdigest(), oid.decode(), path,
            ))
        blobs.stdin.close()
        if blobs.wait() != 0:
            raise RuntimeError("git cat-file failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", nargs="?", default="HEAD")
    args = parser.parse_args()
    inventory(args.revision, csv.writer(sys.stdout, delimiter="\t", lineterminator="\n"))


if __name__ == "__main__":
    main()
