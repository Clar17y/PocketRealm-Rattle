"""Draw the exact opening-hit intervals checked against both 6,000-pair grids."""


def bands():
    for damage in range(1, 61):
        defend = max(1, int(damage * (1 - 0.35)))
        channel = 3 * damage // 2
        yield defend, channel


def chart():
    wins = sum(100 - channel for _, channel in bands())
    losses = sum(defend for defend, _ in bands())
    flips = 6000 - wins - losses
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 526" role="img" aria-labelledby="title desc">',
             '<title id="title">Where one extra resource point changes the winner</title>',
             '<desc id="desc">One grid for each of two actions. At ten incoming damage, players with 7 to 15 HP win when forced to defend and lose when they can channel.</desc>',
             '<rect width="920" height="526" fill="#fcfbf7"/>',
             '<g font-family="system-ui, sans-serif" fill="#192b37">',
             '<text x="28" y="37" font-size="23" font-weight="700">When an extra point costs the fight</text>',
             '<text x="28" y="66" font-size="15">Each column tests all 100 starting HP values. Both channeled actions give the same pattern.</text>',
             '<text x="29" y="101" font-size="14" font-weight="600">Starting HP</text>',
             '<rect x="70" y="115" width="540" height="350" fill="#b5e1d5"/>']
    for j, (defend, channel) in enumerate(bands()):
        x = 70 + 9*j
        parts.append(f'<path fill="#cf5a29" d="M{x} {465-3.5*channel} h9 v{3.5*(channel-defend)} h-9z"/>')
        parts.append(f'<path fill="#536678" d="M{x} {465-3.5*defend} h9 V465 h-9z"/>')
    for hp in range(0, 101, 20):
        y = 465 - hp * 3.5
        parts.extend([f'<path d="M70 {y}H610" stroke="#18374c" opacity=".15"/>',
                      f'<text x="58" y="{y+4}" text-anchor="end" font-size="13">{hp}</text>'])
    for d in (1, 10, 20, 30, 40, 50, 60):
        parts.append(f'<text x="{65.5+9*d}" y="486" text-anchor="middle" font-size="13">{d}</text>')
    parts.append('<text x="340" y="511" font-size="14" font-weight="600" text-anchor="middle">Opponent’s raw damage</text>')
    for j, (color, title, count) in enumerate((
            ("#b5e1d5", "Win in both fights", wins),
            ("#cf5a29", "Win only by defending", flips),
            ("#536678", "Lose in both fights", losses))):
        y = 137 + 66*j
        parts.extend([f'<rect x="644" y="{y-12}" width="16" height="16" rx="2" fill="{color}"/>',
                      f'<text x="671" y="{y+1}" font-size="16" font-weight="650">{title}</text>',
                      f'<text x="671" y="{y+23}" font-size="14">{count:,} of 6,000 pairs</text>'])
    parts.extend([
        '<path d="M644 327H888" stroke="#b9c9ca"/>',
        '<text x="644" y="357" font-size="16" font-weight="700">At 10 raw damage</text>',
        '<text x="644" y="386" font-size="15">Defend takes 6 damage.</text>',
        '<text x="644" y="408" font-size="15">Channeling takes 15.</text>',
        '<text x="644" y="440" font-size="15">At 7–15 HP, the extra point</text>',
        '<text x="644" y="462" font-size="15">turns a win into a loss.</text>',
        '<rect x="151" y="412.5" width="9" height="31.5" fill="none" stroke="#142a39" stroke-width="2.5"/>',
        '</g>', '</svg>'])
    return "\n".join(parts) + "\n"
