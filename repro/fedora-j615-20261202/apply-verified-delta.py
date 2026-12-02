#!/usr/bin/env python3
"""Apply one verified source delta to a disposable, already reconstructed tree."""
import argparse, hashlib, json, pathlib, subprocess
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("component", choices=("kernel", "mesa"))
p.add_argument("tree", type=pathlib.Path)
p.add_argument("--verify-only", action="store_true", help="Check preimages without changing files")
a = p.parse_args()
root = a.tree.resolve(strict=True)
bundle = pathlib.Path(__file__).resolve().parent / a.component
manifest = json.loads((bundle / "file-hashes.json").read_text())
def verify(stage):
    for rel, hashes in manifest.items():
        path = (root / rel).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise SystemExit(f"Invalid source path: {rel}")
        with path.open("rb") as f:
            actual = hashlib.file_digest(f, "sha256").hexdigest()
        if actual != hashes[stage]:
            raise SystemExit(f"{stage} fingerprint mismatch: {rel}: {actual}")
verify("before")
patch = str(bundle / "qualified-delta.patch")
subprocess.run(["git", "apply", "--check", patch], cwd=root, check=True)
if not a.verify_only:
    subprocess.run(["git", "apply", patch], cwd=root, check=True)
    verify("after")
print(f"{a.component}: {'PREIMAGE' if a.verify_only else 'ROUNDTRIP'}_PASS ({len(manifest)} files)")
