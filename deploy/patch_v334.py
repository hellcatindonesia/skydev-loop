#!/usr/bin/env python3
"""Patch v333 -> v334: sensor Unicode confusable + hewan dikecualikan.

Basis v333 sensor panel dipertahankan (config chatCensor333, relay+echo,
template/emoji/balloon aman, log tanpa isi chat). v334 memperkuat
normalisasi: NFKD, confusable Cyrillic/Greek/Armenian/Coptic/Georgian/
IPA/small-caps, fullwidth, mathematical, enclosed (circled/parenthesized/
squared/negative/regional), superscript/subscript, digit Indic/enclosed,
leet simbol, zero-width/format/bidi/tag/combining bypass dibersihkan
(emoji ZWJ/VS/flag dipertahankan).

Nama hewan TIDAK disensor (pet): anjing/kampret dihapus dari default,
daftar hewan jadi pengecualian default, dan config lama tersimpan
dimigrasi sekali (hewan dikeluarkan dari daftar sensor + pengecualian
hewan digabung). Sesudah migrasi, pilihan admin di panel dihormati
persis: hewan hanya ikut tersensor bila admin menambahkannya ke daftar
sensor DAN menghapusnya dari pengecualian.
"""
import sys
src = open(sys.argv[1], encoding="utf-8").read(); out = src
def rep(old, new, n=1):
    global out
    assert out.count(old) == n, (old[:160], out.count(old))
    out = out.replace(old, new)

rep("SERVER_VERSION=333", "SERVER_VERSION=334")

NEW = r'''_LEET333={"0":"o","1":"i","2":"z","3":"e","4":"a","5":"s","6":"g",
          "7":"t","8":"b","9":"g","@":"a","$":"s","!":"i","+":"t",
          "€":"e","£":"l","¥":"y","¢":"c","©":"c","®":"r","°":"o",
          "º":"o","ª":"a","§":"s","¶":"p","†":"t","•":"o","|":"i"}
_LEET_SYMBOL334=set("@$!+€£¥¢©®°ºª§¶†•|")
# v334 confusable: satu glyph mirip -> huruf latin. Nilai "x|y" =
# alternatif satu posisi (mis. Cyrillic н mirip h, bunyi n; р mirip p,
# bunyi r; у mirip y, bunyi u). Nilai tanpa "|" = urutan (æ=ae, ŋ=ng).
# Kanonik tambahan: l->i, v->u, y->i (anjyng/shyt/pussies ikut pola).
_CONFUSABLE334={}
for _g334,_d334 in [
 ("аαɑɐᴀաⲁაᎪꭺªⱭӑӓᐊ","a"),
 ("вʙβϐɓƀⲃბßƄɃьъ","b"),
 ("сϲςƈ©¢Ͻɕʗᑕ","c"),
 ("ԁɗđðɖƌⲇდᎠꭰᵈᶁᶑ","d"),
 ("еєεϵәəɛɇӗӭԑⲉეᎬꭼɘǝƐʚɜɞᵉₑ","e"),
 ("ƒʄϝᶠⲫ","f"),
 ("ɡɢƍᵍգგӷʛɣγցᶢ","g"),
 ("һнħɦʜⲏჰʰ","h"),
 ("іїιıɪӏⲓიᎥꭵɨɩᵢⁱᶦ","i"),
 ("јʝɟϳʲյჯɈ","j"),
 ("кκƙĸʞⲕკᏦᵏₖᶄ","k"),
 ("ℓʟłɫƚⲗლᏞˡₗɬɭɮʅᶅᶩ","l"),
 ("мμɱᴍⲙმᵐₘᶬ","m"),
 ("пηνπնⲛნɴɲɳƞⁿₙᵑᶮ","n"),
 ("оοօⲟოɔɒøƟɵɶɷʘ°ºᵒₒᴏθ","o"),
 ("рρպⲡპƤᴘᵖₚϱ","p"),
 ("ԛʠɋɊ","q"),
 ("гʀʁɹɻɾⲣრƦʳᵣɍɼɽʴʵᶉ","r"),
 ("ѕσʃʂʆꜱსƨˢₛſ§ᶊ","s"),
 ("тτŧƭᴛⲧტ†ʇʈᵗₜᵵᶵ","t"),
 ("уυւⲩუʉʊɯɰᴜᵘᵤµƱᶸ","u"),
 ("ʋƲᴠᵛᵥվვ","v"),
 ("шщωʍᴡᵚշშ","w"),
 ("хχխⲭხˣₓᶍ","x"),
 ("ψʏʎɏƳƴʸᵧ","y"),
 ("зζƵƶʐʑʒʓᴢᶻᶎզზⲍ","z"),
 ("бբ","b"),("дդձძԀԁԂԃԄԅԆԇ","d"),("եէը","e"),("ⲅգგ","g"),
 ("զժჟ","z"),("ծճչჩცწჭ","c"),("թտთტⲑ","t"),
 ("իი","i"),("լლ","l"),("կկკქ","k"),("հჰ","h"),
 ("մმ","m"),("նნ","n"),("ոო","o"),("պპფփ","p"),
 ("ջჯ","j"),("ղռრ","r"),("սს","s"),("վვ","v"),
 ("շშ","w"),("քყ","q"),("ֆ","f"),("խხ","x"),
 ("л","l"),("и","i"),("й","i"),("ф","f"),("ц","u"),
 ("ч","y"),("э","e"),("ё","e"),("ґ","g"),("ѓ","g"),
 ("ќ","k"),("ѝ","i"),("џ","j"),("ѡ","o"),("ѣ","e"),
 ("ѧ","a"),("ѫ","u"),("ѯ","x"),("ѱ","y"),("ѳ","o"),
 ("ѵ","u"),("ҁ","c"),("ҋ","i"),("ҏ","p"),("ғ","g"),
 ("җ","z"),("ҙ","z"),("қ","k"),("ҝ","k"),("ҟ","k"),
 ("ҡ","k"),("ң","n"),("ҥ","n"),("ҧ","p"),("ҩ","o"),
 ("ҫ","s"),("ҭ","t"),("ү","u"),("ұ","u"),("ҳ","h"),
 ("ҷ","c"),("ҽ","e"),("ҿ","e"),("ӛ","e"),("ӝ","z"),
 ("ӟ","z"),("ӡ","z"),("ӣ","i"),("ӥ","i"),("ӧ","o"),
 ("ө","o"),("ӫ","o"),("ӯ","u"),("ӱ","u"),("ӳ","u"),
 ("ӵ","c"),("ӹ","y"),("ӻ","g"),("ӽ","h"),("ӿ","h"),
 ("ԉ","i"),("ԋ","n"),("ԍ","g"),("ԏ","n"),("ԑ","e"),
 ("ԓ","i"),("ԕ","e"),("ԗ","e"),("ԙ","e"),("ԝ","w"),
 ("ξ","x"),("ϸ","s"),("Ϻ","m"),("ϼ","r"),("ϴ","o"),
 ("ϒ","u"),("ⲋ","z"),("ⲍ","z"),("ⲑ","t"),("ⲯ","q"),
 ("ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘꟴʀꜱᴛᴜᴠᴡˣʏᴢ","abcdefghijklmnopqrstuvwxyz"),
]:
    if len(_d334)==1:
        for _c334 in _g334: _CONFUSABLE334[_c334]=_d334
    else:
        for _c334,_v334 in zip(_g334,_d334): _CONFUSABLE334[_c334]=_v334
_CONFUSABLE334.update({
 "в":"b|u","с":"c|s","ϲ":"c|s","ς":"s|c","ⲥ":"c|s","н":"h|n",
 "ⲏ":"h|n","р":"p|r","ρ":"p|r","ϱ":"p|r","у":"y|u","υ":"u|y",
 "х":"x|h|k","χ":"x|h","п":"n|p","η":"n|h|e","ν":"u|n","π":"n|p",
 "ϖ":"n|p","μ":"u|m","σ":"s|o","φ":"o|f","ϕ":"o|f","γ":"g|r|y",
 "ɣ":"g|y","г":"r|g","з":"z|e","ɔ":"o|c","ə":"e|a","ә":"e|a",
 "ω":"w|o","ⲱ":"w|o","ո":"o|n","ս":"s|u","ɥ":"h|y","ʌ":"u|a",
 "ß":"b|s","þ":"p|b","ŋ":"ng","æ":"ae","œ":"oe","ʧ":"ch",
 "ʤ":"j","ʣ":"dz","ʥ":"dz","ʦ":"ts","ʨ":"tc","ʩ":"f",
 "Ꜳ":"aa","ꜳ":"aa","Ꜵ":"ao","ꜵ":"ao","Ꜷ":"au","ꜷ":"au",
 "Ꜹ":"av","ꜹ":"av","Ꜻ":"av","ꜻ":"av","Ꜽ":"ay","ꜽ":"ay",
 "Ꝏ":"oo","ꝏ":"oo","Ꝡ":"vy","ꝡ":"vy",
 "ս":"s|u","и":"i|u|n","ф":"f|o","я":"r|y","ю":"io",
 "ы":"y|b","Ϲ":"c|s","Ͻ":"c|s","л":"l|n",
})
try:
    del _g334,_d334,_c334,_v334
except Exception:
    pass
def _chat_canon334(s):
    return "".join({"l":"i","v":"u","y":"i"}.get(c,c) for c in s)
def _chat_norm_alts334(ch):
    # satu karakter asli -> [(alternatif,...), ...] per posisi pola.
    if ch in "yY": return [("i","u")]
    if ch in "qQ": return [("q","o","g")]
    if ch in "zZ": return [("z","s")]
    val=None
    if ch in _CONFUSABLE334:
        val=_CONFUSABLE334[ch]
    elif len(ch.lower())==1 and ch.lower() in _CONFUSABLE334:
        val=_CONFUSABLE334[ch.lower()]
    elif len(ch.upper())==1 and ch.upper() in _CONFUSABLE334:
        val=_CONFUSABLE334[ch.upper()]
    else:
        o=ord(ch)
        if 0x1F1E6<=o<=0x1F1FF:      # regional indicator 🇦-🇿
            val=chr(ord("a")+o-0x1F1E6)
        elif 0x1F150<=o<=0x1F169:    # negative circled 🅐-🅩
            val=chr(ord("a")+o-0x1F150)
        elif 0x1F170<=o<=0x1F189:    # negative squared 🅰-🆉
            val=chr(ord("a")+o-0x1F170)
    if val is not None:
        if "|" in val:
            return [tuple(_chat_canon334(x) for x in val.split("|") if x)]
        return [(_chat_canon334(x),) for x in val]
    # NFKD: fullwidth, mathematical, circled/parenthesized/squared,
    # superscript/subscript, aksen, ligature, digit enclosed, dll.
    result=[]
    for c in unicodedata.normalize("NFKD",ch):
        if unicodedata.combining(c): continue
        if c in _LEET333:
            result.append((_chat_canon334(_LEET333[c]),)); continue
        if (c in _CONFUSABLE334
                or (len(c.lower())==1 and c.lower() in _CONFUSABLE334)
                or (len(c.upper())==1 and c.upper() in _CONFUSABLE334)):
            result.extend(_chat_norm_alts334(c)); continue
        d=None
        try: d=unicodedata.digit(c)
        except Exception: d=None
        if d is not None and ord(c)>127:
            # digit Indic/Arab/Thai/dll -> digit -> leetspeak
            result.append((_chat_canon334(_LEET333.get(str(d),str(d))),))
            continue
        cl=c.lower()
        if cl.isalnum():
            result.append((_chat_canon334(cl),))
    return result
def _chat_norm_char333(ch):
    return "".join(alt[0] for alt in _chat_norm_alts334(ch))
def _chat_norm_word333(word):
    # kata config -> pola cocok (alternatif pertama, tanpa pemisah,
    # huruf berulang diringkas); frasa boleh, spasi diabaikan.
    out333=""; last333=""
    for ch in str(word or ""):
        alts334=_chat_norm_alts334(ch)
        if not alts334:
            last333=""; continue
        for alt in alts334:
            c=alt[0]
            if c!=last333:
                out333+=c; last333=c
    return out333
def _chat_clean_words333(raw):
    if isinstance(raw,str):
        items=re.split(r"[\n,;]+",raw)
    elif isinstance(raw,(list,tuple)):
        items=list(raw)
    else:
        items=[]
    out333=[]; seen=set()
    for it in items:
        w=str(it or "").strip().strip("#").strip()
        if not w or w.startswith("#"): continue
        w=w[:64]
        key=_chat_norm_word333(w)
        if not key or key in seen: continue
        seen.add(key); out333.append(w)
        if len(out333)>=500: break
    return out333
# v334 nama hewan (pet) tidak disensor: pengecualian default +
# migrasi config lama. bitch/pussy/dick tetap disensor karena
# makian kasar jelas, bukan nama hewan netral (dog/cat/puppy/
# kitten di bawah tidak disensor). bajing (tupai) dikecualikan,
# bajingan tetap disensor karena rentangnya lebih panjang.
_CHAT_ANIMAL_ALLOW334=[
 "anjing","babi","kucing","kelinci","hamster","marmut","burung",
 "ikan","kura","kura-kura","penyu","ular","kuda","sapi","kerbau",
 "kambing","domba","ayam","bebek","angsa","monyet","kera","tikus",
 "kodok","katak","cicak","tokek","kadal","iguana","biawak","komodo",
 "buaya","landak","rubah","serigala","harimau","singa","macan",
 "gajah","jerapah","zebra","panda","koala","kanguru","beruang",
 "rusa","kijang","tupai","bajing","musang","luwak","kelelawar",
 "kampret","kepiting","udang","gurita","hiu","paus","lumba",
 "lumba-lumba","penguin","elang","beo","nuri","merak","kakatua",
 "burung hantu","kuda laut","anjing laut","bintang laut","ubur",
 "ubur-ubur","berang-berang","sigung","rakun","keledai","bagal",
 "onta","alpaka","llama","wombat","platipus","trenggiling",
 "badak","kudanil","antelop","banteng","menjangan","pelanduk",
 "kancil","babirusa","anoa","lebah","semut","kupu","kupu-kupu",
 "laba","laba-laba","siput","cacing","ulat","belalang","jangkrik",
 "capung","kumbang","nyamuk","lalat","kecoa","rayap","kutu",
 "tungau","kalajengking","kelabang","lipan","dog","puppy","pup",
 "doggy","cat","kitten","kitty","pig","piglet","rabbit","bunny",
 "hamster","bird","fish","turtle","tortoise","snake","horse",
 "pony","cow","calf","goat","sheep","lamb","chicken","chick",
 "duck","duckling","goose","monkey","mouse","rat","frog","toad",
 "lizard","gecko","iguana","hedgehog","fox","wolf","tiger","lion",
 "elephant","giraffe","zebra","panda","koala","kangaroo","bear",
 "deer","squirrel","bat","crab","shrimp","octopus","shark","whale",
 "dolphin","penguin","owl","eagle","parrot","peacock","raccoon",
 "otter","skunk","ferret","guinea pig","sugar glider","dragon",
 "unicorn","dinosaur","dino","crocodile","alligator","jellyfish",
 "starfish","seahorse","seal","walrus","polar bear","red panda",
 "caterpillar","butterfly","bee","ant","spider","snail","worm",
]
_ANIMAL_NORM334=set(_chat_norm_word333(w) for w in _CHAT_ANIMAL_ALLOW334)
def _chat_clean_config333(raw):
    if not isinstance(raw,dict): raw={}
    words=_chat_clean_words333(raw.get("words")) if "words" in raw else list(_CHAT_CENSOR_DEFAULT333)
    allow=_chat_clean_words333(raw.get("allowWords")) if "allowWords" in raw else []
    if not raw.get("animalExempt334"):
        # migrasi sekali config lama/default: hewan keluar dari
        # daftar sensor, pengecualian hewan digabung di depan.
        # Config yang disimpan panel v334 membawa penanda ini dan
        # sesudah itu pilihan admin dihormati persis (hewan bisa
        # disensor lagi hanya bila ditambah manual + dihapus dari
        # pengecualian).
        words=[w for w in words
               if _chat_norm_word333(w) not in _ANIMAL_NORM334]
        merged=[]; seen=set()
        for w in list(_CHAT_ANIMAL_ALLOW334)+allow:
            key=_chat_norm_word333(w)
            if key and key not in seen:
                seen.add(key); merged.append(w)
        allow=merged[:500]
    return {"enabled":bool(raw.get("enabled",True)),
            "words":words,"allowWords":allow,"animalExempt334":True}
def chat_censor_config333(refresh=False):
    with _CHAT_CENSOR_LOCK333:
        if _CHAT_CENSOR_CACHE333[0] is None or refresh:
            try: raw=(load_state() or {}).get("chatCensor333")
            except Exception: raw=None
            _CHAT_CENSOR_CACHE333[0]=_chat_clean_config333(raw)
        cfg=_CHAT_CENSOR_CACHE333[0]
        return {"enabled":cfg["enabled"],"words":list(cfg["words"]),
                "allowWords":list(cfg["allowWords"]),
                "animalExempt334":True}
_FORMAT_STRIP334=set([0x00AD,0x034F,0x061C,0x115F,0x1160,0x17B4,
    0x17B5,0x180B,0x180C,0x180D,0x180E,0x180F,0x200B,0x200E,0x200F,
    0x202A,0x202B,0x202C,0x202D,0x202E,0x2060,0x2061,0x2062,0x2063,
    0x2064,0x2066,0x2067,0x2068,0x2069,0x206A,0x206B,0x206C,0x206D,
    0x206E,0x206F,0x3164,0xFEFF,0xFFA0,0xFFF9,0xFFFA,0xFFFB])
def _chat_meaningful334(txt,i,step):
    j=i+step
    while 0<=j<len(txt):
        o=ord(txt[j])
        if (o in _FORMAT_STRIP334 or o in (0x200C,0x200D)
                or 0xFE00<=o<=0xFE0F or 0xE0100<=o<=0xE01EF
                or 0xE0020<=o<=0xE007F or unicodedata.combining(txt[j])
                or unicodedata.category(txt[j]) in ("Mn","Mc","Me")):
            j+=step; continue
        return txt[j]
    return ""
def _chat_emoji_side334(ch):
    if not ch or _chat_norm_alts334(ch): return False
    if ord(ch)>=0x1F000: return True
    return unicodedata.category(ch).startswith("S")
def _chat_strip_char334(body,i,ch):
    # zero-width/format/bidi/tag bypass dibuang dari teks bebas;
    # ZWJ/VS emoji dan tag bendera dipertahankan.
    o=ord(ch)
    if o in _FORMAT_STRIP334: return True
    if o in (0x200C,0x200D):
        prev=_chat_meaningful334(body,i,-1)
        nxt=_chat_meaningful334(body,i,1)
        return not (_chat_emoji_side334(prev)
                    and _chat_emoji_side334(nxt))
    if 0xFE00<=o<=0xFE0F or 0xE0100<=o<=0xE01EF:
        prev=_chat_meaningful334(body,i,-1)
        return not (prev and (_chat_emoji_side334(prev)
                              or prev in "#*0123456789"))
    if 0xE0020<=o<=0xE007F or o==0xE0001:
        j=i-1
        while j>=0 and 0xE0020<=ord(body[j])<=0xE007F: j-=1
        return not (j>=0 and ord(body[j])==0x1F3F4)
    return False
def _chat_stream333(txt):
    # [(alternatif, indeks_awal, indeks_akhir)] huruf berulang dan
    # alternatif yang tumpang tindih diringkas jadi satu posisi.
    stream=[]
    for i,ch in enumerate(txt):
        if ch in _LEET_SYMBOL334:
            # simbol leet: diapit huruf/angka, atau awal kata untuk
            # @/$/+ (@njing, $ialan, +olol). Simbol ekor adalah
            # tanda baca (anjing! tetap kena akarnya, ! tidak jadi i).
            prev=_chat_meaningful334(txt,i,-1)
            nxt=_chat_meaningful334(txt,i,1)
            prev_ok=bool(prev) and prev not in _LEET_SYMBOL334 \
                and bool(_chat_norm_alts334(prev))
            next_ok=bool(nxt) and nxt not in _LEET_SYMBOL334 \
                and bool(_chat_norm_alts334(nxt))
            if not ((prev_ok and next_ok)
                    or (next_ok and not prev_ok and ch in "@$+")
                    or ((prev_ok or next_ok) and ch in "†§¶•©®°ºª¢|")):
                continue
        for alt in _chat_norm_alts334(ch):
            # ringkas hanya bila menempel (atau hanya format/combining
            # di antaranya); huruf sama lintas spasi bukan pengulangan
            # (bangsat tolol: t akhir + t awal tetap dua posisi).
            _gap334=txt[stream[-1][2]+1:i] if stream else ""
            _merge334=bool(stream) and bool(set(stream[-1][0]) & set(alt)) \
                and all(_chat_strip_char334(txt,stream[-1][2]+1+_n334,_c334)
                        or unicodedata.combining(_c334)
                        or unicodedata.category(_c334) in ("Mn","Mc","Me")
                        for _n334,_c334 in enumerate(_gap334))
            if _merge334:
                merged=list(stream[-1][0])
                for c in alt:
                    if c not in merged: merged.append(c)
                stream[-1]=(tuple(merged),stream[-1][1],i)
            else:
                stream.append((alt,i,i))
    return stream
_CHAT_PAT_CACHE334={}
def _chat_spans333(txt,words):
    stream=_chat_stream333(txt)
    spans=[]
    suffixes=("iah","kah","nia","kan","ing","ies","ku","mu",
              "an","in","er","ed","es","s","i")
    prefixes=("meng","nge","ng","ber","ter")
    for word in words:
        pat=_CHAT_PAT_CACHE334.get(word)
        if pat is None:
            if len(_CHAT_PAT_CACHE334)>2000: _CHAT_PAT_CACHE334.clear()
            pat=_chat_norm_word333(word)
            _CHAT_PAT_CACHE334[word]=pat
        if not pat or len(pat)>len(stream): continue
        for j in range(len(stream)-len(pat)+1):
            ok=True
            for t in range(len(pat)):
                if pat[t] not in stream[j+t][0]:
                    ok=False; break
            if not ok: continue
            k=j+len(pat)
            # batas kiri: awal, pemisah, atau awalan umum menempel
            # (nganjing/berbangsat/tertolol). kesialan tetap aman:
            # awalan ke- tidak termasuk daftar.
            left_ok=(j==0 or stream[j][1]-stream[j-1][2]>1)
            if not left_ok:
                for pref in prefixes:
                    p=j-len(pref)
                    if p<0: continue
                    if stream[j][1]-stream[j-1][2]>1: continue
                    if p>0 and stream[p][1]-stream[p-1][2]<=1: continue
                    good=True
                    for t in range(len(pref)):
                        if pref[t] not in stream[p+t][0]:
                            good=False; break
                        if t and stream[p+t][1]-stream[p+t-1][2]>1:
                            good=False; break
                    if good:
                        left_ok=True; break
            if not left_ok: continue
            # batas kanan: akhir, pemisah, atau akhiran umum yang
            # diikuti akhir/pemisah (anjinglah, fucking, bitches).
            right_ok=False
            if k>=len(stream) or stream[k][1]-stream[k-1][2]>1:
                right_ok=True
            else:
                for suf in suffixes:
                    e=k+len(suf)
                    if e>len(stream): continue
                    good=True
                    for t in range(len(suf)):
                        if suf[t] not in stream[k+t][0]:
                            good=False; break
                        if stream[k+t][1]-stream[k+t-1][2]>1:
                            good=False; break
                    if not good: continue
                    if e>=len(stream) or stream[e][1]-stream[e-1][2]>1:
                        right_ok=True; break
            if right_ok:
                spans.append((stream[j][1],stream[k-1][2]+1))
    return spans
def censor_chat333(txt):
    body=str(txt or "")
    if not body: return body,0
    # template/emoji asli: payload kunci, bukan teks bebas.
    if re.match(r"(?i)^(emoji|sticker|gif|balloon|emote|gesture)=",body):
        return body,0
    cfg=chat_censor_config333()
    spans=[]
    if cfg["enabled"] and cfg["words"]:
        allow_spans=_chat_spans333(body,cfg["allowWords"])
        for a,b in _chat_spans333(body,cfg["words"]):
            if any(a>=x and b<=y for x,y in allow_spans): continue
            if (a,b) not in spans: spans.append((a,b))
    in_span=[False]*len(body)
    for a,b in spans:
        for i in range(a,b): in_span[i]=True
    out334=[]; hits=0
    for a,b in spans:
        if any(_chat_norm_alts334(body[i]) for i in range(a,b)):
            hits+=1
    for i,ch in enumerate(body):
        if _chat_strip_char334(body,i,ch): continue
        if in_span[i]:
            # combining/zalgo/enclosing di dalam rentang dibuang,
            # glyph yang menyumbang huruf jadi asterisk (termasuk
            # enclosed/regional/simbol leet), pemisah & emoji utuh.
            if unicodedata.combining(ch) or \
                    unicodedata.category(ch) in ("Mn","Mc","Me"):
                continue
            if _chat_norm_alts334(ch):
                out334.append("*"); continue
        out334.append(ch)
    return "".join(out334),hits

'''

# --- ganti blok sensor v333 (leet s/d censor) dengan v334 ---
start = out.index("_LEET333=")
end = out.index("# v283 helper panel")
assert "def censor_chat333" in out[start:end]
out = out[:start] + NEW + out[end:]

# --- default: hewan keluar (anjing, kampret) ---
rep('''_CHAT_CENSOR_DEFAULT333=["anjing","bangsat","bajingan","brengsek",
 "kampret","keparat","jancok","ngentot","kontol","memek",
 "tolol","goblok","sialan","fuck","shit","bitch","asshole",
 "bastard","dick","pussy"]''',
'''_CHAT_CENSOR_DEFAULT333=["bangsat","bajingan","brengsek",
 "keparat","jancok","ngentot","kontol","memek",
 "tolol","goblok","sialan","fuck","shit","bitch","asshole",
 "bastard","dick","pussy"]''')

# --- komentar kepala sensor ---
rep("# --- v333 sensor chat custom server-side ---",
    "# --- v333/v334 sensor chat custom server-side ---")

# --- simpan panel: pilihan admin sesudah migrasi dihormati persis ---
rep('''        cfg=_chat_clean_config333({"enabled":obj.get("enabled",True),
            "words":obj.get("words"),"allowWords":obj.get("allowWords")})''',
'''        cfg=_chat_clean_config333({"enabled":obj.get("enabled",True),
            "words":obj.get("words"),"allowWords":obj.get("allowWords"),
            "animalExempt334":True})''')

# --- log tag v334, tetap tanpa isi chat ---
rep('log_block("chat-v333"', 'log_block("chat-v334"', n=2)

# --- panel: teks confusable + hewan + manual, textarea pengecualian ---
rep("Kata di bawah diganti asterisk di bubble pemain lain dan echo pengirim. Huruf besar, aksen, leetspeak (anj1ng), huruf berulang (anjiiing), dan pemisah (a.n.j.i.n.g) ikut terdeteksi. Template dan emoji asli tidak disentuh. Satu kata/frasa per baris, maks 500.",
    "Kata di bawah diganti asterisk di bubble pemain lain dan echo pengirim. Huruf besar, aksen, leetspeak, huruf berulang, pemisah antarhuruf, huruf mirip Cyrillic/Greek/fullwidth/mathematical/enclosed/superscript/small-caps, dan zero-width/combining ikut terdeteksi. Nama hewan (anjing, babi, kucing, dog, cat, dan hewan lain) tidak disensor karena pet: hewan ada di pengecualian default. Bila admin sengaja ingin menyensor nama hewan, tambahkan ke daftar sensor DAN hapus dari pengecualian; menambah saja tanpa menghapus pengecualian tidak akan menyensornya. Template dan emoji asli tidak disentuh. Satu kata/frasa per baris, maks 500.")
rep('<textarea name="chatCensorAllow" rows="3">',
    '<textarea name="chatCensorAllow" rows="8">')

open(sys.argv[2], "w", encoding="utf-8").write(out)
print("patch v334 OK", len(src), "->", len(out))
