"""Build the two offline readers from README.md. Dependency: markdown-it-py."""
from pathlib import Path
import re
from markdown_it import MarkdownIt

root = Path(__file__).resolve().parent.parent
markdown = MarkdownIt("commonmark", {"html": True}).enable("table")
link_pattern = re.compile(r'\[([^\]]+)\]\(')


def choose(label, lang):
    uz, sep, en = label.partition(" / ")
    return en if sep and lang == "en" else uz


def edition(source, lang):
    lines = []
    fenced = False
    for line in source.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced:
            if line.startswith(("**UZ** ", "**EN** ")):
                if not line.startswith(f"**{lang.upper()}** "):
                    continue
                line = line[7:]
            elif line.startswith("#"):
                prefix, label = re.fullmatch(r"(#+ (?:\d+\. )?)(.*)", line).groups()
                if prefix == "# ":
                    line = "# " + ("Tizim dizayni" if lang == "uz" else "System design")
                else:
                    line = prefix + choose(label, lang)
            elif line.startswith("|"):
                line = "|".join(choose(cell.strip(), lang) for cell in line.split("|"))
            elif re.match(r'^\d+\. \[', line):
                line = link_pattern.sub(lambda m: "[" + choose(m[1], lang) + "](", line)
        lines.append(line)
    html = markdown.render("\n".join(lines))
    return re.sub(r'<p><a id="([a-z]+)"></a></p>\s*<h2>', r'<h2 id="\1">', html)


style = """
:root{color-scheme:light dark;--bg:#fcfbf7;--fg:#243430;--accent:#14644f;--line:#d3dbd4;--soft:#f0f3ed}
@media(prefers-color-scheme:dark){:root{--bg:#17201f;--fg:#e4ece7;--accent:#94d7b6;--line:#40504b;--soft:#26322e}}
*{box-sizing:border-box}html{scroll-padding-top:5rem}body{background:var(--bg);color:var(--fg);margin:0;padding-top:3.7rem;font:17px/1.7 system-ui,sans-serif}
header{background:var(--bg);border-bottom:1px solid var(--line);position:fixed;inset:0 0 auto;z-index:1}
nav,main{max-width:48rem;margin:auto;padding:0 1.2rem}nav{height:3.7rem;display:flex;align-items:center;gap:.7rem}
nav strong{flex:1}nav a{padding:.16rem .65rem}a{color:var(--accent);text-underline-offset:.18em}
nav [aria-current]{background:var(--accent);color:var(--bg);border-radius:.3rem}main{padding-bottom:5rem}
h1,h2,h3{line-height:1.24;text-wrap:balance}h1{font-size:clamp(2.5rem,8vw,4.3rem);margin:1em 0 .35em}
h2{margin:2.3em 0 .8em;padding-top:.6em;border-top:1px solid var(--line)}h3{margin:1.9em 0 .5em}
img{width:auto;max-width:100%;max-height:32rem;display:block;margin:1.3rem auto;background:#f7f8f4;border-radius:.5rem}
pre{overflow-x:auto;background:var(--soft);border:1px solid var(--line);border-radius:.5rem;padding:1rem;font-size:.88em}
code{font-family:ui-monospace,monospace}.scroll{overflow:auto}table{border-collapse:collapse;font-size:.91em}
th,td{text-align:left;vertical-align:top;border-bottom:1px solid var(--line);padding:.55rem}th{background:var(--soft)}
@media print{header{display:none}pre{white-space:pre-wrap}img{max-height:18rem}h2,h3{break-after:avoid}}
"""
script = """
document.querySelectorAll('nav a[hreflang]').forEach(link => {
  link.addEventListener('click', () => {
    const headings = [...document.querySelectorAll('main h2[id]')];
    const target = document.getElementById(location.hash.slice(1));
    const nearTop = target && target.getBoundingClientRect().top >= 0
      && target.getBoundingClientRect().top < window.innerHeight / 2;
    const here = nearTop ? target : headings.filter(h => h.getBoundingClientRect().top <= 110).at(-1);
    link.hash = here ? here.id : '';
  });
});
"""
source = (root / "README.md").read_text()
for lang, file in (("uz", "index.html"), ("en", "en.html")):
    title = "Tizim dizayni" if lang == "uz" else "System design"
    body = edition(source, lang).replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    switches = " ".join(f'<a href="{target}" hreflang="{code}" lang="{code}"'
                        + (' aria-current="page"' if lang == code else '') + f'>{code.upper()}</a>'
                        for code, target in (("uz", "index.html"), ("en", "en.html")))
    (root / file).write_text(f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>{style}</style></head><body><header><nav><strong>{title}</strong>{switches}</nav></header>
<main>{body}</main><script>{script}</script></body></html>
""")
