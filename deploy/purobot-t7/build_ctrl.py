#!/usr/bin/env python3
"""Build a Localkit-compatible ctrl for the Purobot Crystal (T7) from the
device's OWN stock /app/bin/ctrl, whatever its firmware version.

The upstream ctrl_patched only swaps the embedded GlobalSign Root CA PEM
(1280 bytes) for the Sensou CA that signs the Localkit broker and API
certificates - but it is built for an older firmware and breaks Wi-Fi on
firmware 420. Applying the same swap to the stock binary keeps it
compatible.

Usage: build_ctrl.py ctrl_stock ctrl_patched ctrl_out sensou_ca.pem
"""
import re
import sys

stock_path, patched_path, out_path, ca_path = sys.argv[1:5]
pat = rb'-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----'
stock = open(stock_path, 'rb').read()
patched = open(patched_path, 'rb').read()
old = re.search(pat, stock, re.S)
new = re.search(pat, patched, re.S)
if not old or not new:
    sys.exit('certificate not found')
if len(old.group(0)) != len(new.group(0)):
    sys.exit('certificate sizes differ: %d vs %d' % (len(old.group(0)), len(new.group(0))))
out = stock[:old.start()] + new.group(0) + stock[old.end():]
assert len(out) == len(stock)
open(out_path, 'wb').write(out)
open(ca_path, 'wb').write(new.group(0) + b'\n')
print('%s OK (%d bytes)' % (out_path, len(out)))
