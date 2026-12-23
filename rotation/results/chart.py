"""Draw the range of eight process medians and pooled median at each length."""
from statistics import median

COLORS = {"rattle": "#9d3f14", "numeric": "#096659", "rust": "#45589d"}


def chart(data):
    def x(ns):
        return 196 + ns / 1e6 * 26

    timings = data["warm_ns"]["rattle"]
    short, long = (median(row[size] for row in timings) / 1e6 for size in ("1", "256"))
    doc = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 430" role="img" aria-labelledby="title desc">',
           '<title id="title">Shorter names in one record reduce Rattle batch time</title>',
           f'<desc id="desc">Rattle falls from {long:.2f} to {short:.2f} milliseconds. Numeric Node and Rust change little.</desc>',
           '<rect width="940" height="430" fill="#fbfbf8"/>',
           '<g font-family="system-ui, sans-serif" fill="#19293b">',
           '<text x="24" y="34" font-size="22" font-weight="700">Warm time for all 8,192 conversions</text>',
           '<text x="24" y="61" font-size="15">Only the 128 names in one record change. Time in milliseconds, lower is faster.</text>']
    for i in range(0, 26, 5):
        px = x(i * 1e6)
        doc.append(f'<path d="M{px} 104V370" stroke="#d7dbd8"/>')
        doc.append(f'<text x="{px}" y="94" text-anchor="middle" font-size="14">{i}</text>')
    for i, (engine, label) in enumerate((("rattle", "Rattle"), ("numeric", "Numeric Node"), ("rust", "Rust"))):
        samples = data["warm_ns"][engine]
        color = COLORS[engine]
        y = 125 + 92 * i
        doc.append(f'<text x="24" y="{y+24}" fill="{color}" font-size="16" font-weight="700">{label}</text>')
        for j, size in enumerate(("1", "16", "64", "256")):
            line = y + 18 * j
            ns = [row[size] for row in samples]
            mid = median(ns)
            groups = [median(ns[b:b+16]) for b in range(0, 128, 16)]
            doc.extend([
                f'<text x="177" y="{line+4}" text-anchor="end" font-size="13">{size} B</text>',
                f'<path d="M{x(min(groups)):.2f} {line} H{x(max(groups)):.2f}" stroke="{color}" stroke-width="3"/>',
                f'<circle cx="{x(mid):.2f}" cy="{line}" r="5" fill="{color}"/>',
                f'<text x="{x(max(groups))+12:.2f}" y="{line+4}" font-size="13">{mid/1e6:.2f}</text>',
            ])
    doc.extend(['<text x="24" y="402" font-size="14">B = bytes per name. Dots show the median of 128 passes. Lines span the eight process medians.</text>',
                '</g>', '</svg>'])
    return "\n".join(doc) + "\n"
