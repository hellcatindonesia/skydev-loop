#!/bin/sh
set -e
cd "$(dirname "$0")"
# Pillow tidak dipasang lewat pip di sini: main.py memasangnya
# sendiri (wheel ke .pylibs) di background dan tetap jalan tanpanya.
# Wajib python3: "python" di image AppHost menunjuk Python 2.7.
exec python3 -u bot.py
