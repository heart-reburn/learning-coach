"""Concept-map renderer: clusters of rows of nodes, labelled edges, optional loops. Returns an inline bilingual svg."""
import hashlib
import html
import json
import sys

W = 500
W_LOOP = 524  # wider canvas when a loop edge puts a rotated label right of the loop line
KINDS = ("start", "decision", "trap", "outcome")
X0 = 4
CW = 468
NH = 68
GAP = 64
HEAD = 44
PAD = 16
CGAP = 52
LOOPX = 484
HEADLEN = 10.5  # arrowhead length in map units, fixed so a lit (thicker) arrow keeps the same head
LANE = 14  # a loop's lane runs this far above or below the row: past any arrowhead (HEADLEN), short of mid-gap labels (17)
PAD_LOOP = 24  # deeper cluster bottom when a map has a loop, so a lane under the last row stays inside the cluster


def esc(s):
    return html.escape(s)


def render(clusters, edges, aria):
    if not clusters:
        raise ValueError("cmap: no clusters given")
    for cen, czh, rows in clusters:
        if not rows:
            raise ValueError(f"cmap: cluster '{cen}' is empty; give it at least one row of nodes")
        for row in rows:
            if not 1 <= len(row) <= 3:
                raise ValueError(f"cmap: cluster '{cen}' has a row of {len(row)} nodes; a row holds 1 to 3 nodes; split it into two rows")
            for node in row:
                if len(node) not in (3, 4):
                    raise ValueError(f"cmap: node {node!r} in cluster '{cen}' must be (id, english, second language[, kind])")
                if len(node) == 4 and node[3] not in KINDS:
                    raise ValueError(f"cmap: node {node[0]!r} has kind {node[3]!r}; use one of {', '.join(KINDS)}")
    # The marker id comes from the map's content, so two maps on one page never share an id.
    mid = 'ah-' + hashlib.sha1(json.dumps([aria, clusters, edges], ensure_ascii=False).encode()).hexdigest()[:6]
    loops = [e for e in edges if len(e) > 4 and e[4] == "loop"]
    if len(loops) > 1:
        raise ValueError(f"cmap: {len(loops)} loop edges; a map holds one loop; draw the other way back as a plain dashed edge (kind 'dash') or split the map")
    W_ = W_LOOP if loops else W
    pad = PAD_LOOP if loops else PAD
    N = {}
    out = []
    y = 4
    g = 0
    CL = {}
    CB = {}
    for cen, czh, rows in clusters:
        ch = HEAD + len(rows) * NH + (len(rows) - 1) * GAP + pad
        out.append(f'<rect class="cluster" x="{X0}" y="{y}" width="{CW}" height="{ch}" rx="12"/>')
        out.append(
            f'<text class="en cl" x="{X0+12}" y="{y+17}">{esc(cen)}</text>'
            f'<text class="l2 cl" x="{X0+12+len(cen)*6.6+12:.0f}" y="{y+17}">{esc(czh)}</text>'
        )
        CB[cen] = (y, y + ch)
        ry = y + HEAD
        for row in rows:
            n = len(row)
            w = {1: 280, 2: 204, 3: 136}[n]
            xs = {
                1: [X0 + (CW - 280) / 2],
                2: [X0 + 14, X0 + CW - 14 - 204],
                3: [X0 + 10, X0 + (CW - 136) / 2, X0 + CW - 10 - 136],
            }[n]
            for (i, en, zh, *kd), x in zip(row, xs):
                N[i] = (x, ry, w, NH, en, zh, g, kd[0] if kd else "")
                CL[i] = cen
            g += 1
            ry += NH + GAP
        y += ch + CGAP
    H = y - CGAP + 8

    def anchor(i, s):
        x, y, w, h = N[i][:4]
        return {"t": (x + w / 2, y), "b": (x + w / 2, y + h), "l": (x, y + h / 2), "r": (x + w, y + h / 2)}[s]

    def rightmost(i):
        return not any(N[j][6] == N[i][6] and N[j][0] > N[i][0] for j in N)

    for i, (x, y, w, h, en, zh, _, kind) in N.items():
        out.append(f'<rect class="node{" " + kind if kind else ""}" data-node="{esc(i)}" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>')
        for cls, t in (("en", en), ("l2", zh)):
            ls = t.split("|")
            for k, l in enumerate(ls):
                out.append(
                    f'<text class="{cls}" x="{x+w/2}" y="{y+h/2-(len(ls)-1)*7.5+k*15+4.5:.1f}" text-anchor="middle">{esc(l)}</text>'
                )

    ends = []  # arrow ends already drawn, so the loop leaves or enters a box away from them

    def spot(x, w, y):
        # The lane runs right from this point. Best: no other arrow end between it and the box's right
        # edge, so the lane crosses nothing; otherwise the point farthest from those ends (the lane then
        # crosses an arrow shaft LANE units out, beyond its head).
        taken = [px for px, py in ends if abs(py - y) < 1]
        cands = [x + w * f for f in (0.75, 0.5, 0.25)]
        clear = [c for c in cands if all(px < c - 12 for px in taken)]
        return clear[0] if clear else max(cands, key=lambda c: min(abs(c - px) for px in taken))

    for e in sorted(edges, key=lambda e: len(e) > 4 and e[4] == "loop"):  # loops last, after the arrows they avoid
        if len(e) < 4 or e[0] not in N or e[1] not in N:
            raise ValueError(f"cmap: edge {e!r} must be (from_id, to_id, english, second language[, kind]) with ids that exist as nodes")
        a, b, len_, lzh = e[:4]
        kind = e[4] if len(e) > 4 else ""
        dash = " dash" if kind in ("dash", "loop") else ""
        if kind == "loop":
            # Run the loop up the right-hand lane. A node with another box to its right is left from its
            # bottom (lane just under its row) and entered from its top (lane just above its row), so the
            # dashed line never crosses a box, a label, or the in-row arrows on the node's sides.
            lane, off = LOOPX, LANE
            ax, ay, aw, ah = N[a][:4]
            bx, by, bw, bh = N[b][:4]
            if rightmost(a):
                src = [anchor(a, "r")]
            else:
                ex = spot(ax, aw, ay + ah)
                src = [(ex, ay + ah), (ex, ay + ah + off)]
            if rightmost(b):
                dst = [anchor(b, "r")]
            else:
                nx = spot(bx, bw, by)
                dst = [(nx, by - off), (nx, by)]
            pts = src + [(lane, src[-1][1]), (lane, dst[0][1])] + dst
            lx, ly = lane + 12, (src[-1][1] + dst[0][1]) / 2  # inside W_LOOP, so the rotated label is not clipped
            half = max(len(len_) * 5.6, len(lzh) * 10.5) / 2 + 4  # the label stands on its side, so its length runs up and down
            if 2 * half > H:
                raise ValueError(f"cmap: loop label {len_!r} / {lzh!r} is longer than the map is tall; shorten it")
            ly = min(max(ly, half), H - half)  # keep the whole label on the canvas when the loop is short
        else:
            ra, rb = N[a][6], N[b][6]
            if ra == rb:
                s1, s2 = ("r", "l") if N[a][0] < N[b][0] else ("l", "r")
            else:
                s1, s2 = ("b", "t") if rb > ra else ("t", "b")
            p1, p2 = anchor(a, s1), anchor(b, s2)
            if s1 in "bt":
                ca, cb = p1[0], p2[0]
                p1 = (p1[0] + max(-N[a][2] / 2 + 14, min(N[a][2] / 2 - 14, (cb - ca) * 0.3)), p1[1])
                p2 = (p2[0] + max(-N[b][2] / 2 + 14, min(N[b][2] / 2 - 14, (ca - cb) * 0.3)), p2[1])
            pts = [p1, p2]
            t = 0.5
            if CL[a] != CL[b] and p2[1] != p1[1]:
                ym = (CB[CL[a]][1] + CGAP / 2) if rb > ra else (CB[CL[a]][0] - CGAP / 2)
                t = (ym - p1[1]) / (p2[1] - p1[1])
            lx, ly = p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t
        ends += [pts[0], pts[-1]]
        d = "M" + " L".join(f"{px:.0f} {py:.0f}" for px, py in pts)
        out.append(f'<path class="arrow{dash}" data-edge="{esc(a)}->{esc(b)}" d="{d}" marker-end="url(#{mid})"/>')
        if kind == "loop":
            out.append(
                f'<g class="lab-g" data-edge-label="{esc(a)}->{esc(b)}" transform="rotate(-90 {lx:.0f} {ly:.0f})">'
                f'<text class="en lab" x="{lx:.0f}" y="{ly:.0f}" text-anchor="middle">{esc(len_)}</text>'
                f'<text class="l2 lab" x="{lx:.0f}" y="{ly:.0f}" text-anchor="middle">{esc(lzh)}</text></g>'
            )
        else:
            w = max(len(len_) * 5.6, len(lzh) * 10.5) + 12
            out.append(f'<rect class="lbg" data-edge-label="{esc(a)}->{esc(b)}" x="{lx-w/2:.1f}" y="{ly-15:.1f}" width="{w:.1f}" height="30" rx="4"/>')
            out.append(
                f'<text class="en lab" data-edge-label="{esc(a)}->{esc(b)}" x="{lx:.0f}" y="{ly+3.5:.1f}" text-anchor="middle">{esc(len_)}</text>'
                f'<text class="l2 lab" data-edge-label="{esc(a)}->{esc(b)}" x="{lx:.0f}" y="{ly+3.5:.1f}" text-anchor="middle">{esc(lzh)}</text>'
            )

    return (
        f'<svg viewBox="0 0 {W_} {H:.0f}" role="img" aria-label="{esc(aria)}"><title>{esc(aria)}</title>'
        f'<defs><marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="{HEADLEN}" markerHeight="{HEADLEN}" orient="auto">'
        f'<path d="M0 0 L10 5 L0 10 z" fill="currentColor"/></marker></defs>' + "".join(out) + '</svg>'
    )


if __name__ == "__main__":
    # python3 cmap.py < map.json, where map.json is {"aria": "...", "clusters": [[en, zh, [[[id, en, zh[, kind]], ...], ...]], ...], "edges": [[from, to, en, zh[, kind]], ...]}
    spec = json.load(sys.stdin)
    print(render([tuple(c) for c in spec["clusters"]], [tuple(e) for e in spec.get("edges", [])], spec["aria"]))
