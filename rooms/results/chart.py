"""Draw the recorded Spider Nest example using the same fifteen member choices."""


def svg(reference):
    first = reference["themeResults"][0]
    mask = first["example"]["mask"]
    hp = reference["health"][0]
    ink, muted = "#142c41", "#496079"
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="373" viewBox="0 0 1200 373" '
        'role="img" aria-labelledby="title desc">',
        '<title id="title">Spider Nest room placement and initial enemy HP</title>',
        '<desc id="desc">The first three rolls pick the second entry. Moving the elite room from '
        'first to fourth changes total HP from 3940 to 4060. The boss is fixed.</desc>',
        '<rect width="1200" height="373" fill="#f6f8fb" rx="12"/>',
        '<g font-family="DejaVu Sans, sans-serif">',
    ]

    def text(x, y, label, size=16, color=ink, bold=False, anchor="middle"):
        weight = 700 if bold else 400
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                     f'text-anchor="{anchor}" fill="{color}">{label}</text>')

    def box(x, y, width, height, fill):
        parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="6" fill="{fill}"/>')

    text(30, 40, "Spider Nest", 26, ink, True, "start")
    text(1168, 39, "Tier 1  /  Initial enemy HP", 18, muted, False, "end")
    text(30, 94, "Mob draw", 17, muted, True, "start")
    for j in range(15):
        high = (mask >> j) & 1
        x = 170 + j*50
        box(x+2, 69, 46, 34, "#dfc9fa" if high else "#e6ebf2")
        text(x+25, 91, "0.75" if high else "0.25", 15, ink, bool(high))
    text(992, 92, "Fixed", 16, muted, True)
    text(1115, 92, "Total HP", 16, muted, True)
    for y, elite in ((121,0),(219,3)):
        text(30,y+46, "Elite first" if elite==0 else "Elite fourth", 18, ink, True, "start")
        j = total = 0
        for room in range(4):
            special = room==elite
            n = 3 if special else 4
            x = 170 + j*50
            box(x+2, y, 50*n-4, 78, "#154f57" if special else "#d6e9ec")
            color = "#ffffff" if special else ink
            text(x+25*n, y+25, "ELITE" if special else "TRASH", 14, color, True)
            for _ in range(n):
                value = hp[2*int(special)+((mask >> j) & 1)]
                text(195+50*j, y+59, value, 18, color, True)
                total += value
                j += 1
        box(942, y, 100, 78, "#253e58")
        text(992, y+25, "BOSS", 14, "#ffffff", True)
        text(992, y+59, f"{hp[7]:,}", 18, "#ffffff", True)
        total += hp[7]
        if j != 15 or total != first["example"]["hp"][elite]:
            raise ValueError("Figure disagrees with game example")
        text(1115, y+49, f"{total:,}", 25, ink, True)
    text(30, 344, "Each column uses the same draw in both layouts. Only the room assigned to it changes.",
         17, muted, False, "start")
    parts.extend(["</g>", "</svg>"])
    return "\n".join(parts)+"\n"
