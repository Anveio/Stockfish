"""Replay the two leaf functions symbolically. Only the emitted ARM64 subset is supported.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def capture(path):
    def lines(*args):
        return subprocess.check_output([*args, str(path)], text=True).splitlines()
    def section(*args):
        mem = {}
        for line in lines("otool", *args):
            if re.fullmatch(r'[a-f0-9]{16}(?:\s+[a-f0-9]{8})+\s*', line):
                addr, *words = line.split()
                for i, w in enumerate(words):
                    mem[int(addr, 16)+4*i] = w
        return mem
    text = section("-t")
    const = section("-s", "__TEXT", "__const")
    syms = {l.split()[2]:int(l.split()[0],16) for l in lines("nm","-n")
            if re.match(r'^[0-9a-f]{16} [Tt] ',l)}
    leaves = {}
    for name in ("_sf_before","_sf_after"):
        addr = syms[name]
        words = []
        for k in range(64):
            words.append(text[addr+4*k])
            if words[-1] == "d65f03c0":
                break
        leaves[name] = dict(address=hex(addr), words=words)
    return dict(leaves=leaves, constants={hex(a):w for a,w in const.items()})

# Input bytes are (board, index). A symbolic bit -k means byte k-1 matched,
# +k means it differed. 0 is always clear. Lanes are little endian.
def replay(leaf, constants):
    v, x = {}, {}
    pc = int(leaf["address"],16)
    expected = list(range(1,65))
    def bits(i):
        a = v[i]
        require(len(a)==128 and all(type(t) is int for t in a), "expected 128 symbolic bits")
        return a
    def board(base, offset):
        require(base in (0,1) and base not in x and 0 <= offset <= 48, "invalid input load")
        return [(base,offset+i) for i in range(16)]
    for step, word in enumerate(leaf["words"]):
        w = int(word,16)
        require(0 <= w < 2**32, "invalid word")
        d,n,m = w & 31, (w>>5)&31, (w>>16)&31
        two, three = w & 0xfffffc00, w & 0xffe0fc00
        if two == 0x4c400000:  # LD4.16B, no writeback
            group = sum([board(n,k) for k in (0,16,32,48)], [])
            for i in range(4):
                v[(d+i)%32] = group[i::4]
        elif (w & 0xffc00000) == 0xad400000:  # LDP Q, signed scaled offset
            off = ((w>>15)&127)
            off = (off if off<64 else off-128)*16
            other = (w>>10)&31
            require(d!=other, "unpredictable load")
            v[d],v[other] = board(n,off),board(n,off+16)
        elif three == 0x6e208c00:  # CMEQ.16B
            require(len(v[n])==len(v[m])==16, "expected two input vectors")
            ans = []
            for a,b in zip(v[n],v[m]):
                require(type(a) is tuple and type(b) is tuple and
                        a[0]!=b[0] and a[1]==b[1], "mismatched square comparison")
                ans += [-1-a[1]]*8
            v[d] = ans
        elif two in (0x6f0f4400,0x6f0e4400,0x6f0c4400):  # SRI.16B
            s = 16 - ((w>>16)&15)
            a,b = bits(d),bits(n)
            v[d] = [b[i+s] if i%8 < 8-s else a[i] for i in range(128)]
        elif two == 0x0f0c8400:  # SHRN.8B by 4
            a = bits(n)
            v[d] = [a[16*j+4+i] for j in range(8) for i in range(8)] + [0]*64
        elif (w & 0x9f00001f) == 0x90000008:  # ADRP X8
            imm = (((w>>5)&0x7ffff)<<2) | ((w>>29)&3)
            if imm >= 1<<20:
                imm -= 1<<21
            x[8] = (pc & ~4095) + imm*4096
        elif (w & 0xffc003e0) == 0x3dc00100:  # LDR Q, [X8, #unsigned scaled offset]
            addr = x[8] + 16*((w>>10)&4095)
            require(type(addr) is int, "bad literal address")
            raw = b"".join(int(constants[hex(addr+j)],16).to_bytes(4,"little")
                           for j in (0,4,8,12))
            v[d] = raw
        elif three == 0x4e601c00:  # BIC.16B, constant AND NOT symbolic
            require(type(v[n]) is bytes, "expected byte mask")
            v[d] = [-t if v[n][i//8] & (1<<(i%8)) else 0
                    for i,t in enumerate(bits(m))]
        elif three == 0x4e20bc00:  # ADDP.16B
            a = bits(n)+bits(m)
            out = []
            for j in range(0,256,16):
                for i in range(j,j+8):
                    lo,hi = a[i],a[i+8]
                    require(lo==0 or hi==0, "possible carry")
                    out.append(lo or hi)
            v[d] = out
        elif two == 0x9e660000 and d in (8,0):  # FMOV Xd, Dn
            x[d] = bits(n)[:64]
        elif w == 0xaa2803e0:  # MVN X0, X8
            require(all(x[8]), "inverting a known zero is unsupported")
            x[0] = [-t for t in x[8]]
        elif w == 0xd65f03c0:  # RET
            require(step+1 == len(leaf["words"]), "unexpected tail")
            require(x[0]==expected, "the returned mask does not match the specification")
            return
        else:
            raise ValueError(f"unmodelled instruction at {hex(pc)}: {word}")
        pc += 4
    raise ValueError("no return")

def check(data):
    for name in ("_sf_before","_sf_after"):
        leaf=data["leaves"][name]
        replay(leaf,data["constants"])
        print(f"{name}: {len(leaf['words'])} instructions. All 64 bits equal their own byte-inequality predicate.")

if __name__ == "__main__":
    if len(sys.argv)==1:
        raise SystemExit("Usage: python3 verify.py ./replay [output.json]")
    else:
        sample=capture(sys.argv[1])
        check(sample)
        if len(sys.argv)==3:
            Path(sys.argv[2]).write_text(json.dumps(sample,indent=2)+"\n")
