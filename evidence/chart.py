"""A static, offline SVG of the native medians in comparison.md."""
from html import escape
from math import log
from comparison import native_pair


def chart(trials):
    points = []
    for area,(label,files,_) in trials.items():
        first = next(iter(files.values()))
        a,b = native_pair(area,first)
        points.append((label,a,b))
    points.sort(key=lambda p:p[1]*p[2])
    height = 238+34*len(points)
    left,right = 300,925
    low = min(0.32,min(min(a,b) for _,a,b in points))
    high = max(2.05,max(max(a,b) for _,a,b in points))

    def x(value):
        return round(left+(right-left)*log(value/low)/log(high/low),1)

    def label(at,y,text,size=17,color="#172f49",anchor="start",weight=400):
        lines.append(f'<text x="{at}" y="{y}" text-anchor="{anchor}" fill="{color}" '
                     f'font-size="{size}" font-weight="{weight}">{escape(text)}</text>')

    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 {height}" '
             f'width="1180" height="{height}" role="img" aria-labelledby="title description">',
             '<title id="title">Warm Rust time divided by warm Rattle time</title>',
             '<desc id="description">Left of one favors Rust, right of one favors Rattle. '
             'Circles show original order and diamonds show shuffled order. See comparison.md for the full table.</desc>',
             '<rect width="100%" height="100%" fill="#fafbf9"/>',
             '<g font-family="Arial, Helvetica, sans-serif">']
    label(34,47,"Which native worker finishes first?",32,weight=700)
    label(35,81,"Warm median time in Rust divided by Rattle’s time for the same batch",20,"#455a6d")
    label(left,122,"Rust faster",17,"#453b86",weight=700)
    label(right,122,"Rattle faster",17,"#02635f","end",700)
    label(1044,122,"Original",16,"#42566e","end",700)
    label(1145,122,"Shuffled",16,"#42566e","end",700)
    bottom = height-63
    split = x(1)
    lines.append(f'<rect x="{left}" y="158" width="{split-left:.1f}" height="{bottom-158}" fill="#f0eff9"/>')
    lines.append(f'<rect x="{split}" y="158" width="{right-split:.1f}" height="{bottom-158}" fill="#e7f5f2"/>')
    for v,caption in ((1/3,"⅓"),(0.5,"0.5"),(2/3,"⅔"),(1,"1.0"),(1.5,"1.5"),(2,"2.0")):
        xx = x(v)
        color = "#21374b" if v==1 else "#c6d1d5"
        lines.append(f'<path d="M{xx} 158V{bottom}" stroke="{color}" stroke-width="{2 if v==1 else 1}"/>')
        label(xx,148,caption,16,"#455a6d","middle")
    for index,(name,a,b) in enumerate(points):
        y = 181+34*index
        xa,xb = x(a),x(b)
        label(35,y+5,name,17,weight=600 if (a-1)*(b-1)<0 else 400)
        lines.extend([f'<path d="M{xa} {y-3}L{xb} {y+3}" stroke="#6e7f93" stroke-width="2"/>',
                      f'<circle cx="{xa}" cy="{y-3}" r="5.5" fill="white" stroke="#17446d" stroke-width="2.5"/>',
                      f'<path d="M{xb} {y-4}l7 7 -7 7 -7 -7Z" fill="#c25217" stroke="white" stroke-width="1"/>'])
        label(1044,y+5,f"{a:.3f}",17,"#17446d","end")
        label(1145,y+5,f"{b:.3f}",17,"#a3400e","end")
    y = height-26
    lines.extend([f'<circle cx="42" cy="{y-5}" r="5.5" fill="white" stroke="#17446d" stroke-width="2.5"/>',
                  f'<path d="M242 {y-12}l7 7 -7 7 -7 -7Z" fill="#c25217"/>'])
    label(58,y,"Original order",16)
    label(258,y,"Shuffled",16)
    label(400,y,"Bold labels indicate a change of leader. Equal distances show equal factors.",16,"#455a6d")
    return "\n".join([*lines,"</g>","</svg>",""])
