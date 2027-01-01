#!/usr/bin/env python3
# Patch v289 -> v290 Pet Parade stage mudah-normal-hard.
# Log sesi Bartes 2027-01-02 06:14-06:16 WIB: ronde1 race_01
# dur75 mulai 06:14:51, tap sampai total39, disconnect
# 06:16:01 state playing -- 5 detik sebelum RoundFinished.
# Pet terasa muncul tanpa henti, stage tidak berganti.
# Probe asli: GameState game berjalan easy_01 dur27 total20
# correct12; ronde probe race_01 75/52/34, medium_01
# 30/47/22, hard_04 30/25/25. v290 ronde1 easy_01 capture
# supaya alur mudah -> medium -> hard berganti jelas.
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
assert "SERVER_VERSION=289" in s, "bukan v289"
assert "parade-v290" not in s, "sudah v290"
s = s.replace("SERVER_VERSION=289", "SERVER_VERSION=290", 1)

old_rounds = '''V289_PARADE_ROUNDS=(("race_01",75,52,34,50),
                    ("medium_01",30,47,22,0),
                    ("hard_04",30,25,25,0))'''
new_rounds = '''# v290: ronde1 easy_01 capture GameState probe (dur27
# total20 correct12), bukan race_01 dur75 yang terasa
# tanpa henti di HP Bartes. Stage mudah->medium->hard.
V289_PARADE_ROUNDS=(("easy_01",27,20,12,0),
                    ("medium_01",30,47,22,0),
                    ("hard_04",30,25,25,0))'''
assert s.count(old_rounds) == 1, "rounds tidak ketemu"
s = s.replace(old_rounds, new_rounds, 1)

# Log parade ditandai v290 supaya sesi tes berikutnya jelas.
assert s.count('"parade-v289"') >= 10
s = s.replace('"parade-v289"', '"parade-v290"')

# Health server string jangan basi di v288.
old_health = '"server":"pkxd-server-v288","version":SERVER_VERSION'
new_health = '"server":"pkxd-server-v%d"%SERVER_VERSION,"version":SERVER_VERSION'
assert s.count(old_health) == 1, "health string tidak ketemu"
s = s.replace(old_health, new_health, 1)

open(path, "w", encoding="utf-8").write(s)
print("PATCH V290 OK")
