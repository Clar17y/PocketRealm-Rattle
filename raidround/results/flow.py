"""Plot the recorded assignment of two hit draws at the 0.5 threshold."""


def svg(example):
    first, second = example["first"], example["second"]
    colors = {499: "#a9431d", 500: "#126359"}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 354" role="img" aria-labelledby="title desc">',
             '<title id="title">Pinning the first enemy can move a hit to the second</title>',
             '<desc id="desc">The player starts at ten HP. The physical hit takes one HP, the magic hit takes ten. Pinning the first enemy leaves zero or ten HP depending on the draw assignment.</desc>',
             '<rect width="960" height="354" fill="#fbfaf6"/>',
             '<g fill="#172f3f" font-family="system-ui, sans-serif">',
             '<text x="28" y="37" font-weight="700" font-size="23">Which attack gets the first roll?</text>',
             '<text x="28" y="64" font-size="15">One player starts at 10 HP. Armour reduces physical damage. Magic bypasses that armour.</text>']
    for x, label in ((28, "Run"), (300, "Physical enemy"), (555, "Magic enemy"), (814, "HP left")):
        parts.append(f'<text x="{x}" y="107" font-size="15" font-weight="700">{label}</text>')
    for i, (name, codes, record) in enumerate(zip(
            ("Neither enemy pinned", "Pinned, same sequence", "Pinned, same enemy rolls"),
            ((first, second), (None, first), (None, second)), example["runs"], strict=True)):
        y = 143 + i*65
        parts.extend([f'<path d="M28 {y-23}H930" stroke="#cad2d5"/>',
                      f'<text x="28" y="{y+12}" font-size="16">{name}</text>'])
        for x, key, draw in zip((300,555), ("physical","magic"), codes, strict=True):
            ink = colors.get(draw, "#596975")
            label = "Pinned" if draw is None else f"{draw/1000:.3f}  ·  " + ("Hit" if draw < 500 else "Miss")
            spent = "No draw" if draw is None else f"{record[key]} damage"
            parts.extend([f'<text x="{x}" y="{y}" font-size="16" font-weight="650" fill="{ink}">{label}</text>',
                          f'<text x="{x}" y="{y+22}" font-size="14" fill="#505e6b">{spent}</text>'])
        hp = record["remaining"]
        parts.append(f'<text x="832" y="{y+15}" text-anchor="middle" font-size="24" font-weight="700">{hp}</text>')
    parts.append('<text x="28" y="334" font-size="14">A hit requires a roll below 0.500. Both attacks have raw damage 10.</text></g></svg>')
    return "\n".join(parts) + "\n"
