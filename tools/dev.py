import re, sys, os, glob

TPL = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<base href="../" />
<meta name="viewport" content="width=1920, height=1080" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>html,body{{margin:0;width:1920px;height:1080px;overflow:hidden;background:#000;}}</style>
</head>
<body>
{content}
<script>
setTimeout(function(){{
  var t = parseFloat(new URLSearchParams(location.search).get('t') || '0');
  document.querySelectorAll('.clip[data-start]').forEach(function(el){{
    var s = parseFloat(el.dataset.start), d = parseFloat(el.dataset.duration || '3');
    if (!(t >= s && t < s + d)) el.style.display = 'none';
  }});
}}, 40);
</script>
</body>
</html>
"""

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def build(path):
    s = open(path, encoding="utf-8").read()
    m = re.search(r"<template>(.*)</template>", s, re.S)
    if not m:
        print("no template:", path); return
    content = m.group(1)
    name = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join(ROOT, "_dev", "_dev_" + name + ".html")
    open(out, "w", encoding="utf-8").write(TPL.format(content=content))
    print("wrote", out)

for p in sys.argv[1:] or glob.glob(os.path.join(ROOT, "compositions", "*.html")):
    build(p)
