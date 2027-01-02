#!/usr/bin/env python3
# Patch v291 -> v292: Pet Parade GameFinished tidak muncul.
# Bukti log AppHost sesi Bartes 2027-01-02 07:22 WIB:
# RoundFinished ronde3 07:22:26 skor ronde25 total59, lalu
# disconnect 07:22:52 state=interval, GameFinished belum
# terkirim. Akar: _parade_round_finished menjadwalkan
# _parade_start_round +13dtk, lalu start_round ronde habis
# menjadwalkan _parade_finish +13dtk lagi = 26dtk. Probe
# asli run 53213412704: RoundFinished ronde3 t191.654 ->
# GameFinished t204.962 = 13.3dtk, satu interval saja.
# Perbaikan: ronde terakhir langsung jadwalkan finish
# sesudah satu interval; start_round ronde habis finish
# segera (jaga-jaga jalur lain). QuestReward GameFinished
# disamakan probe: hanya f1 Money (+f2 lootbox milestone),
# tanpa f3/f4 nol eksplisit.
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
assert "SERVER_VERSION=291" in s, "bukan v291"
assert "parade-v292" not in s, "sudah v292"
s = s.replace("SERVER_VERSION=291", "SERVER_VERSION=292", 1)

def rep(old, new, count=1):
    global s
    assert s.count(old) == count, "anchor count %d != %d: %r" % (
        s.count(old), count, old[:160])
    s = s.replace(old, new, count)

# start_round ronde habis: interval sudah dilewati pemanggil,
# finish segera, jangan tambah interval kedua.
rep("""        if idx>=len(V289_PARADE_ROUNDS):
            _parade_timer(g,V289_PARADE_INTERVAL_SECS,_parade_finish)
            return""",
"""        if idx>=len(V289_PARADE_ROUNDS):
            # v292: interval antar ronde sudah dilewati sebelum
            # start_round dipanggil; probe asli GameFinished
            # 13.3dtk sesudah RoundFinished ronde3, bukan 26dtk.
            _parade_timer(g,0.05,_parade_finish)
            return""")

# round_finished ronde terakhir: langsung finish sesudah
# satu interval, bukan start_round + interval lagi.
rep("""    sent=_parade_broadcast(g,payload)
    log_block("parade-v291","RoundFinished game=%s ronde=%d skorRondeTotal=%s terkirim=%d"%(
        g["id"][:8],g["round"],_scores,sent))
    _parade_timer(g,V289_PARADE_INTERVAL_SECS,_parade_start_round)""",
"""    sent=_parade_broadcast(g,payload)
    log_block("parade-v292","RoundFinished game=%s ronde=%d skorRondeTotal=%s terkirim=%d"%(
        g["id"][:8],g["round"],_scores,sent))
    if g["round"]>=len(V289_PARADE_ROUNDS):
        # v292 ronde terakhir: satu interval lalu GameFinished
        # (probe asli 13.3dtk). Dulu start_round menambah
        # interval kedua sehingga popup hadiah tidak muncul
        # dan pemain disconnect di state interval.
        _parade_timer(g,V289_PARADE_INTERVAL_SECS,_parade_finish)
    else:
        _parade_timer(g,V289_PARADE_INTERVAL_SECS,_parade_start_round)""")

# QuestReward samakan probe: f1 Money saja (+f2 milestone).
rep("""        if milestone:
            _qr+=pb_msg(2,pb_int(1,49)+pb_msg(2,money()))
        _qr+=pb_int(3,0)+pb_int(4,0)""",
"""        if milestone:
            _qr+=pb_msg(2,pb_int(1,49)+pb_msg(2,money()))
        # v292 probe asli QuestReward hanya f1 Money; f3/f4
        # nol eksplisit dibuang agar bentuk persis capture.""")

s = s.replace('log_block("parade-v291"', 'log_block("parade-v292"')
open(path, "w", encoding="utf-8").write(s)
print("patch v292 OK")
