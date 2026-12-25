"""Inline a lesson page's stylesheet and scripts into one standalone html file: python3 bundle.py page.html out.html
Use it to share a page, or to show it inline in a chat. Warns above 512 KB."""
import os
import re
import sys


def bundle(src, out):
    base = os.path.dirname(os.path.abspath(src))
    page = open(src, encoding="utf8").read()

    def read(ref):
        return open(os.path.join(base, ref), encoding="utf8").read().replace("</", "<\\/")

    page = re.sub(r'<link rel="stylesheet" href="([^"]+)">', lambda m: "<style>\n" + read(m.group(1)).replace("<\\/", "</") + "\n</style>", page)
    page = re.sub(r'<script src="([^"]+)"></script>', lambda m: "<script>\n" + read(m.group(1)) + "\n</script>", page)
    left = re.findall(r'(?:src|href)="\.\./[^"]*"', page)
    open(out, "w", encoding="utf8").write(page)
    kb = os.path.getsize(out) / 1024
    if left:
        print("warning: still links outside the file:", ", ".join(left), file=sys.stderr)
    if kb > 512:
        print(f"warning: {kb:.0f} KB is over the 512 KB inline limit", file=sys.stderr)
    return kb


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 bundle.py page.html out.html")
    print(f"wrote {sys.argv[2]} ({bundle(*sys.argv[1:]):.0f} KB)")
