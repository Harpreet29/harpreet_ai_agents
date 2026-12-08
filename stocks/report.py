"""Turns Claude's Markdown into a Word file, plus the price chart with the key events."""
import json
import re
import shutil
import subprocess

EVENTS_RE = re.compile(r"```events\s*(.*?)```", re.S)


def extract_events(md):
    """Pull out the ```events``` block. Returns (markdown without it, list of {date,label})."""
    events = []
    m = EVENTS_RE.search(md)
    if m:
        try:
            events = [e for e in json.loads(m.group(1)) if "date" in e and "label" in e]
        except Exception:
            events = []
    return EVENTS_RE.sub("", md).strip(), events


def price_chart(hist, title, events, path):
    """5-year close with 50/200-day averages. Key events are numbered on the line and listed below."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    c = hist["Close"]
    marks = []
    for e in events[:10]:
        try:
            d = pd.Timestamp(e["date"])
            d = d.tz_localize(c.index.tz) if c.index.tz is not None and d.tzinfo is None else d
            i = c.index.get_indexer([d], method="nearest")[0]
            marks.append((c.index[i], float(c.iloc[i]), str(e["label"])[:70]))
        except Exception:
            continue
    fig, ax = plt.subplots(figsize=(10, 5.2 + 0.18 * len(marks)))
    ax.plot(c.index, c, lw=1.4, color="#1f4e79", label="Close")
    ax.plot(c.index, c.rolling(50).mean(), lw=1, color="#e69f00", label="50-day average")
    ax.plot(c.index, c.rolling(200).mean(), lw=1, color="#c0392b", label="200-day average")
    for n, (d, y, _) in enumerate(marks, 1):
        ax.annotate(str(n), (d, y), xytext=(0, 14), textcoords="offset points", ha="center", fontsize=9,
                    color="white", bbox=dict(boxstyle="circle,pad=0.25", fc="#1f4e79"),
                    arrowprops=dict(arrowstyle="-", color="#1f4e79", lw=0.8))
    ax.set_title(title)
    ax.grid(alpha=0.25)
    ax.legend(loc="upper left")
    if marks:
        fig.text(0.01, 0.01, "\n".join(f"{n}. {d:%b %Y}: {lab}" for n, (d, _, lab) in enumerate(marks, 1)),
                 fontsize=8, va="bottom")
        fig.subplots_adjust(bottom=0.06 + 0.035 * len(marks))
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def to_docx(md, title, out_dir, chart=None):
    """Write report.md and convert to report.docx with pandoc. Returns the path to send
    (the .docx, or the .md if pandoc is missing or fails)."""
    head = f"# {title}\n\n*Automated analysis. Verify before acting. Not financial advice.*\n\n"
    if chart:
        head += "![Price chart](chart.png)\n\n"
    md_path, docx_path = f"{out_dir}/report.md", f"{out_dir}/report.docx"
    open(md_path, "w", encoding="utf-8").write(head + md)
    if not shutil.which("pandoc"):
        return md_path
    cmd = ["pandoc", "report.md", "-f", "markdown+pipe_tables", "-o", "report.docx"]
    if len(md.split()) > 3000:
        cmd += ["--toc", "--toc-depth=2"]
    r = subprocess.run(cmd, cwd=out_dir, capture_output=True, text=True)
    if r.returncode:
        print("pandoc failed:", r.stderr[-300:])
        return md_path
    return docx_path
