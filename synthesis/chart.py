"""Plot paired ratios with the same log scale for both comparisons."""
from html import escape
from math import log2

from synthesis.summary import direct, relative, selected


def figure(series, trials):
    rows = [(series[k]["title"], relative(v,"numeric"), relative(v,"rust"))
            for k,v in direct(selected(series, trials)).items()]
    rows.sort(key=lambda row: row[1][0] * row[1][1], reverse=True)
    height = 182 + 34*len(rows) + 64
    # A factor of two in either direction occupies the same distance.
    def pos(col, ratio):
        coordinate = 242 + col*380 + (log2(ratio) + 4)*62
        if not 1/16 <= ratio <= 2**1.5:
            raise ValueError("Update the plot range for the new study")
        return coordinate

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 994 {height}" role="img" aria-labelledby="title desc">',
             '<title id="title">Warm computation compared with Rattle</title>',
             '<desc id="desc">Each study shows original and shuffled median ratios against numeric Node and Rust. See RESULTS.md for exact values.</desc>',
             f'<rect width="994" height="{height}" fill="#fbfaf7"/>',
             '<g font-family="system-ui, sans-serif" fill="#1a2d3a">',
             '<text x="25" y="36" font-size="22" font-weight="700">How much time did each worker take relative to Rattle?</text>',
             '<text x="25" y="64" font-size="15">Left of 1×, the other worker finished sooner. Right of 1×, Rattle finished sooner.</text>',
             '<circle cx="32" cy="94" r="5" fill="#155e75"/><text x="45" y="99" font-size="14">Original order</text>',
             '<circle cx="190" cy="94" r="5" fill="#fbfaf7" stroke="#a23e1a" stroke-width="2.6"/>',
             '<text x="203" y="99" font-size="14">Shuffled</text>']
    for col, label in enumerate(("Numeric Node / Rattle", "Rust / Rattle")):
        center = pos(col,0.4)
        parts.append(f'<text x="{center:.1f}" y="128" text-anchor="middle" font-size="16" font-weight="650">{label}</text>')
        for factor, tick in ((1/16,"1/16"),(1/8,"1/8"),(1/4,"1/4"),(1/2,"1/2"),(1,"1×"),(2,"2×")):
            x = pos(col,factor)
            color = "#49677a" if factor==1 else "#d7dcd9"
            parts.append(f'<text x="{x:.1f}" y="153" text-anchor="middle" font-size="13">{tick}</text>')
            parts.append(f'<path d="M{x:.1f} 164V{height-65}" stroke="{color}" stroke-width="{2 if factor==1 else 1}"/>')
    for i,(title,node,rust) in enumerate(rows):
        y = 183 + 34*i
        parts.append(f'<text x="25" y="{y+5}" font-size="14">{escape(title)}</text>')
        for col, values in enumerate((node,rust)):
            a,b = (pos(col,v) for v in values)
            parts.append(f'<path d="M{a:.1f} {y-4}L{b:.1f} {y+4}" stroke="#788993" stroke-width="1.5"/>')
            parts.append(f'<circle cx="{a:.1f}" cy="{y-4}" r="4.5" fill="#155e75"/>')
            parts.append(f'<circle cx="{b:.1f}" cy="{y+4}" r="4.5" fill="#fbfaf7" stroke="#a23e1a" stroke-width="2.4"/>')
    parts.extend([f'<text x="25" y="{height-24}" font-size="14">Median of 128 passes per worker and order. Equal distances represent equal factors of two.</text>',
                  '</g>', '</svg>'])
    return "\n".join(parts) + "\n"
