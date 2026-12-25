# Exact set cover, least CPU: iterative-deepening decision search.
# Parent review 2026-12-25: exactness vs brute force on 512 small cases;
# hard U=40/M=64 batches of 64 run in roughly 0.4-0.5s locally.
#
# For each instance (U <= 40 elements, M <= 64 subsets, answer = fewest
# subsets covering the universe, or -1) the solver first reduces the
# instance: duplicate/empty subsets dropped, dominated subsets removed
# (a subset contained in another is never needed), essential subsets
# forced (an element in exactly one subset), and dominated elements
# removed (if every subset holding f also holds e, covering f covers e;
# one representative of each equal-column class is kept).  The remaining
# elements are relabelled by increasing degree so the lowest set bit of
# the uncovered mask is always a rarest element to branch on.
#
# Then it asks, for k = lower bound, lower bound + 1, ...: can k subsets
# cover what is left?  The depth-first decision search branches on the
# rarest uncovered element over the subsets containing it (largest gain
# first, candidates whose covered part is contained in an earlier
# candidate skipped) and prunes with three bounds:
#   * size: uncovered count > k * largest subset size;
#   * packing: a greedy set of uncovered elements no two of which share
#     a subset (via precomputed conflict masks) larger than k;
#   * gains: the k largest gains (new elements a subset would cover)
#     sum to less than the uncovered count.
# Gains for all subsets at once come from byte tables: for each byte of
# the uncovered mask a 256-entry table holds, packed one byte per
# subset in a big integer, how many elements of that byte each subset
# holds; adding the five table entries gives every subset's gain in
# parallel (gains are <= 40, so no byte carries).  Failed uncovered
# masks are memoised with the largest k they failed for.
#
# Reads the single file in $MAKEFUN_INPUT_DIR (default /input) and
# writes one answer per line to $MAKEFUN_OUTPUT_DIR (default /output)
# under the same id with a .out suffix.  Standard library only (os).
import os

BIT = [1 << i for i in range(40)]


def reduce_instance(U, masks):
    """Return -1 (impossible), an int answer, or (base, uncovered, masks)."""
    full = (1 << U) - 1
    union = 0
    for m in masks:
        union |= m
    if union != full:
        return -1
    masks = list({m for m in masks if m})
    if full in masks:
        return 1
    base = 0
    uncovered = full
    while True:
        ms = [m for m in {m & uncovered for m in masks} if m]
        if not ms:
            return base if uncovered == 0 else -1
        if uncovered in ms:
            return base + 1
        ms.sort(key=int.bit_count, reverse=True)
        kept = []
        for m in ms:
            for k in kept:
                if m | k == k:
                    break
            else:
                kept.append(m)
        ms = kept
        elems = []
        tmp = uncovered
        while tmp:
            b = tmp & -tmp
            elems.append(b.bit_length() - 1)
            tmp ^= b
        cnt = dict.fromkeys(elems, 0)
        owner = {}
        for i, m in enumerate(ms):
            t = m
            while t:
                b = t & -t
                e = b.bit_length() - 1
                t ^= b
                cnt[e] += 1
                owner[e] = i
        ess = {owner[e] for e in elems if cnt[e] == 1}
        if ess:
            for i in ess:
                uncovered &= ~ms[i]
                base += 1
            masks = [m for i, m in enumerate(ms) if i not in ess]
            if uncovered == 0:
                return base
            continue
        col = dict.fromkeys(elems, 0)
        for i, m in enumerate(ms):
            t = m
            while t:
                b = t & -t
                e = b.bit_length() - 1
                t ^= b
                col[e] |= 1 << i
        redundant = 0
        for e in elems:
            ce = col[e]
            for f in elems:
                cf = col[f]
                if cf != ce and cf | ce == ce or (cf == ce and f < e):
                    redundant |= 1 << e
                    break
        if redundant:
            uncovered &= ~redundant
            masks = ms
            if uncovered == 0:
                return base
            continue
        return base, uncovered, ms


def solve(U, masks):
    r = reduce_instance(U, masks)
    if isinstance(r, int):
        return r
    base, u0, ms = r
    # Relabel elements by increasing degree: lowest set bit = rarest.
    elems = []
    t = u0
    while t:
        b = t & -t
        elems.append(b.bit_length() - 1)
        t ^= b
    deg = {e: 0 for e in elems}
    for m in ms:
        t = m
        while t:
            b = t & -t
            deg[b.bit_length() - 1] += 1
            t ^= b
    elems.sort(key=lambda e: deg[e])
    remap = {e: i for i, e in enumerate(elems)}
    n = len(elems)
    ms2 = []
    for m in ms:
        nm = 0
        t = m
        while t:
            b = t & -t
            nm |= BIT[remap[b.bit_length() - 1]]
            t ^= b
        ms2.append(nm)
    ms = ms2
    M = len(ms)
    elem_sets = [[] for _ in range(n)]
    conflict = [0] * n
    for j, m in enumerate(ms):
        t = m
        while t:
            b = t & -t
            e = b.bit_length() - 1
            t ^= b
            elem_sets[e].append(j)
            conflict[e] |= m
    full = (1 << n) - 1
    # Greedy upper bound.
    u = full
    ub = 0
    while u:
        best = max(ms, key=lambda m: (m & u).bit_count())
        u &= ~best
        ub += 1
    maxsz = max(m.bit_count() for m in ms)
    # Lower bound: fewest largest subsets whose sizes reach n.
    sizes = sorted((m.bit_count() for m in ms), reverse=True)
    s = 0
    lb = 0
    for sz in sizes:
        s += sz
        lb += 1
        if s >= n:
            break
    if lb >= ub:
        return base + ub
    # Gain byte tables (see header).
    gtables = []
    for byte in range(5):
        tab = [0] * 256
        for i in range(8):
            e = byte * 8 + i
            if e < n:
                tab[1 << i] = int.from_bytes(
                    bytes(1 if m >> e & 1 else 0 for m in ms), "little")
        for v in range(1, 256):
            lsb = v & -v
            if v != lsb:
                tab[v] = tab[v ^ lsb] + tab[lsb]
        gtables.append(tab)
    G0, G1, G2, G3, G4 = gtables
    failed = {}

    def can(u, k):
        if not u:
            return True
        uc = u.bit_count()
        if uc > k * maxsz:
            return False
        t = u
        c = 0
        while t:
            c += 1
            if c > k:
                return False
            t &= ~conflict[(t & -t).bit_length() - 1]
        prev = failed.get(u)
        if prev is not None and prev >= k:
            return False
        G = (G0[u & 255] + G1[u >> 8 & 255] + G2[u >> 16 & 255]
             + G3[u >> 24 & 255] + G4[u >> 32])
        g = G.to_bytes(M, "little")
        if k == 1:
            return max(g) >= uc
        tot = 0
        need = k
        for v in range(maxsz, 0, -1):
            cnt = g.count(v)
            if cnt >= need:
                tot += v * need
                break
            tot += v * cnt
            need -= cnt
        if tot < uc:
            if prev is None or k > prev:
                failed[u] = k
            return False
        e = (u & -u).bit_length() - 1
        kept = []
        for j in sorted(elem_sets[e], key=g.__getitem__, reverse=True):
            mm = ms[j] & u
            dominated = False
            for x in kept:
                if mm | x == x:
                    dominated = True
                    break
            if not dominated:
                kept.append(mm)
                if can(u & ~ms[j], k - 1):
                    return True
        if prev is None or k > prev:
            failed[u] = k
        return False

    for k in range(lb, ub):
        if can(full, k):
            return base + k
    return base + ub


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as fh:
        nums = list(map(int, fh.read().split()))
    p = 0
    T = nums[p]
    p += 1
    answers = []
    for _ in range(T):
        U = nums[p]
        M = nums[p + 1]
        p += 2
        masks = []
        for _ in range(M):
            k = nums[p]
            p += 1
            m = 0
            for e in nums[p:p + k]:
                m |= BIT[e]
            p += k
            masks.append(m)
        answers.append(str(solve(U, masks)))
    os.makedirs(out_dir, exist_ok=True)
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open(os.path.join(out_dir, out_name), "w") as fh:
        fh.write("\n".join(answers) + "\n")


main()
