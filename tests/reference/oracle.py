"""Independent spelling fixtures and a libhangul oracle. No firmware code here."""
import ctypes as c
import itertools
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
lib = c.CDLL(str(ROOT / ".local/hangul/hangul/libhangul.dylib"))
ptr = c.c_void_p
lib.hangul_ic_new.argtypes = [c.c_char_p]
lib.hangul_ic_new.restype = ptr
lib.hangul_ic_process.argtypes = [ptr, c.c_int]
lib.hangul_ic_process.restype = c.c_bool
lib.hangul_ic_set_option.argtypes = [ptr, c.c_int, c.c_bool]
lib.hangul_ic_delete.argtypes = [ptr]
lib.hangul_ic_delete.restype = lib.hangul_ic_set_option.restype = None
for fn in (lib.hangul_ic_flush, lib.hangul_ic_get_commit_string):
    fn.argtypes = [ptr]
    fn.restype = c.c_wchar_p  # macOS wchar_t and libhangul ucschar are both UTF-32


def compose(keys, layout):
    ic = lib.hangul_ic_new(layout)
    if not ic:
        raise RuntimeError(layout)
    try:
        for option, value in enumerate((False, False, True)):
            lib.hangul_ic_set_option(ic, option, value)
        out = []
        for ch in keys:
            handled = lib.hangul_ic_process(ic, ord(ch))
            out.append(lib.hangul_ic_get_commit_string(ic) or "")
            if not handled:
                out.append(ch)
        out.append(lib.hangul_ic_flush(ic) or "")
        return "".join(out)
    finally:
        lib.hangul_ic_delete(ic)


# Unicode modern syllable order. Test 390 spelling independently of output.
LEADS = "k kk h u uu y i ; ;; n nn j l ll o 0 ' p m".split()
VOWELS = "f r 6 R t c e 7 v vf vr vd 4 b bt bc bd 5 g 8 d".split()
TAILS = [""] + "x F xq s s! S A w D C w3 wq wW wQ V z 3 X q 2 a ! Z E W Q 1".split()
CASES = [
    ("mfskgw", "gksrmf", "한글"), ("kfX", "rkqt", "값"),
    ("jd2uf", "dlTek", "있다"), ("jtXuf", "djqtek", "없다"),
    ("kkf", "Rk", "까"), ("kfkkf", "rkRk", "가까"),
    ("kfxkf", "rkrrk", "각가"), ("mfxk4", "gkrry", "학교"),
    ("<N<L", "2026", "2026"),
]


def syllables():
    for index, tokens in enumerate(itertools.product(LEADS, VOWELS, TAILS)):
        yield "".join(tokens), chr(0xac00 + index)


def check_reference():
    if c.sizeof(c.c_wchar) != 4:
        raise RuntimeError("Need 32-bit wchar_t")
    count = 0
    failures = []
    for keys, expected in syllables():
        actual = compose(keys, b"39")
        count += 1
        if actual != expected:
            failures.append((keys, expected, actual))
    if count != 11172 or failures:
        sys.exit(f"reference count={count}, mismatches={len(failures)} {failures[:10]}")
    for keys, candidate, expected in CASES:
        if compose(keys, b"39") != expected or compose(candidate, b"2") != expected:
            sys.exit(f"invalid reference case: {keys}")
    print("libhangul 39: 11172 syllables, 39/2: 9 examples passed")


if __name__ == "__main__":
    check_reference()
