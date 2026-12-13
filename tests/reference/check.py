from oracle import CASES, ROOT, check_reference, compose, syllables, LEADS, TAILS
import re
import subprocess


def convert(keys):
    result = subprocess.run([ROOT / "build/core-test", "--stream"],
                            input="".join(x + "\n" for x in keys),
                            check=True, text=True, capture_output=True)
    values = result.stdout.splitlines()
    if len(values) != len(keys):
        raise RuntimeError("lost input")
    return values


def expect(actual, wanted, example):
    if actual != wanted:
        raise AssertionError((example, actual, wanted))


check_reference()
# The reference decodes to conjoining Jamo. Translate each Unicode codepoint
# in Unicode order without depending on the firmware's ANSI layout.
header = ROOT / ".local/sources/libhangul/hangul/hangulkeyboard.h"
block = header.read_text().split("hangul_keyboard_table_390[] = {")[1].split("};")[0]
table = [int(x,16) for x in re.findall(r"^\s*(0x[\da-fA-F]+),",block,re.M)]
to_keys = {}
for start, spellings in [
    (0x1100, "r R s e E f a q Q t T d w W c z x v g"),
    (0x1161, "k o i O j p u P h hk ho hl y n nj np nl b m ml l"),
    (0x11a8, "r R rt s sw sg e f fr fa fq ft fx fv fg a q qt t T d w c z x v g"),
]:
    to_keys.update({start+i: key for i,key in enumerate(spellings.split())})
symbols = [chr(n) for n in range(33,127)]
for ch, out in zip(symbols, convert(symbols)):
    jamo = table[ord(ch)]
    expect(out, to_keys.get(jamo, chr(jamo)), ch)
for (src, target, word), value in zip(CASES, convert([case[0] for case in CASES])):
    expect(value, target, src)
    expect(compose(value,b"2"), word, src)

examples = list(syllables())
single = dict(zip(symbols, convert(symbols)))
direct = sum(compose("".join(single[c] for c in s), b"2") == goal for s, goal in examples)
print(f"Direct substitution without lookahead: {direct}/{len(examples)}")
boundaries = ["kf"+tail+lead+"f" for tail in TAILS for lead in LEADS]
boundaries.extend(["k/f", "k9t", "kfxq", "kfxx", "kfqq", "kfw3", "mfskgw kfX", "k8"])
for keys in boundaries:
    examples.append((keys,compose(keys,b"39")))
for (src, expected), out in zip(examples, convert([x[0] for x in examples])):
    expect(compose(out,b"2"), expected, (src,out))
print(f"390 -> HID -> 2: 94 symbols, 9 samples, {len(examples)} syllables/boundaries passed")
