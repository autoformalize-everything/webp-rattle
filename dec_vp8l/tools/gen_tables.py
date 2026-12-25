#!/usr/bin/env python3
"""Prints the lookup tables of libwebp's src/dec/vp8l_dec.c as Rattle constants.

    python3 dec_vp8l/tools/gen_tables.py ../libwebp/src/dec/vp8l_dec.c

The output is pasted into dec_vp8l/src/vp8l_dec.rt (kCodeToPlane).
"""
import re
import sys

src = open(sys.argv[1]).read()


def table(c_name, rattle_name, elem):
    m = re.search(r"static const \w+ %s\[[^\]]*\] = \{(.*?)\};" % c_name, src, re.S)
    values = [v.strip() for v in m.group(1).replace("\n", " ").split(",") if v.strip()]
    print("/// `%s`" % c_name)
    print("const %s: [%s; %d] = [" % (rattle_name, elem, len(values)))
    for i in range(0, len(values), 12):
        print("    " + ", ".join(values[i:i + 12]) + ",")
    print("];")


table("kCodeToPlane", "K_CODE_TO_PLANE", "u8")
table("kCodeLengthCodeOrder", "K_CODE_LENGTH_CODE_ORDER", "u8")
