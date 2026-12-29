"""Inspect public text, PDF text/links and nested archives before handoff.
Images require a separate visual review. This check never logs matching values.
"""
from pathlib import Path
import io
import json
import re
import subprocess
import sys
import zipfile

FORBIDDEN = re.compile(rb"(?i)0x[0-9a-f]{40}(?![0-9a-f])|/home/|BEGIN [A-Z ]*PRIVATE KEY|github_pat_")
ALLOWED = {
    "receipts.json": {"chain","registry_sha256","distinct_pairs","receipts","total_usdc"},
    "summary.json": {"basis","sha256","steps_count_usdc","net","w0_to_w5_count_usdc","x402scan",
                     "pair_usdc","pair_share_w0_pct","pair_share_w1_pct","pair_removed","shares_pct","payer_floors"},
}


def inspect(name,data,depth=0):
    path=Path(name)
    if path.suffix == ".zip":
        if depth >= 3:
            raise ValueError("Unexpected archive depth")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for item in z.infolist():
                if not item.is_dir():
                    inspect(item.filename,z.read(item),depth+1)
        return
    if path.suffix == ".pdf":
        data=b" ".join(subprocess.check_output(cmd,input=data) for cmd in
                      (["pdftotext","-","-"],["pdfinfo","-url","-"]))
    elif path.suffix == ".json":
        obj=json.loads(data)
        if set(obj)!=ALLOWED.get(path.name):
            raise ValueError("Unexpected JSON fields")
        if path.name=="receipts.json":
            if any(set(r)!={"block","timestamp","transaction","USDC"} for r in obj["receipts"]):
                raise ValueError("Unexpected receipt fields")
        elif set(obj["sha256"])!={"s3","s4"}:
            raise ValueError("Unexpected summary digest fields")
        data=json.dumps(obj).encode()
    elif path.suffix not in (".html",".css",".woff2",".ttf",".txt",".md",".png",".py",".svg") and path.name not in ("LICENSE","SHA256SUMS"):
        raise ValueError("Unapproved export type")
    if FORBIDDEN.search(data) or FORBIDDEN.search(name.encode()):
        raise ValueError("Potential private data in export")


if __name__=="__main__":
    folder=Path(sys.argv[1])
    files=[f for f in folder.rglob("*") if f.is_file()]
    if not files:
        raise ValueError("Empty export")
    for f in files:
        inspect(f.name,f.read_bytes())
    print(len(files),"files inspected, including PDF text and ZIP contents")
