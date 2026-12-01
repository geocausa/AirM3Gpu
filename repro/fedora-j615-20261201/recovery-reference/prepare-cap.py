#!/usr/bin/python3
"""Stage only controller inputs; never modify /boot or GRUB."""
import sys, re, json, hashlib
from pathlib import Path
from controller import ROOT, Controller, atomic, sha, require, Live
cap=int(sys.argv[1])
require(1<=cap<=8,'cap out of range')
require(sha(ROOT/'controller.py')=='97e64ed01382e2a2329ef114addf74973902bcfb00c094905da1351d2368d29d','controller changed')
require(sha(ROOT/'cap1-inputs/manifest.json')=='ed29f54f5d37663e534c0397fe75b80dcb3727ddfc9df78f011286a9adc2e46b','original manifest changed')
require(sha(ROOT/'cap1-inputs/entry.conf')=='0c40e25440fc9c8bed771da4ff0b7de10cf1f4c5da159c627bce26b26560c3d3','original entry changed')
Controller().preflight()
base=(ROOT/'cap1-inputs/entry.conf').read_text()
require(base.count('asahi.t8122_pstate_cap=1')==1,'unexpected entry')
require('asahi.m3_thermal=' not in base,'thermal override refused')
entry=base.replace('asahi.t8122_pstate_cap=1',f'asahi.t8122_pstate_cap={cap}').encode()
m=json.loads((ROOT/'cap1-inputs/manifest.json').read_text())
m['hashes']['entry.conf']=hashlib.sha256(entry).hexdigest()
manifest=(json.dumps(m,indent=2)+'\n').encode()
# A crash between writes can only leave mismatched staging inputs; original ESP stays stock.
atomic(ROOT/'entry.conf',entry)
atomic(ROOT/'manifest.json',manifest)
print(json.dumps(Controller().preflight(),indent=2))
print('CAP',cap,'ENTRY SHA',sha(ROOT/'entry.conf'),'MANIFEST SHA',sha(ROOT/'manifest.json'))
