"""Convert the clean Engineering Access docx (v7) into the journal LaTeX layout used before.
Usage: python docx2tex.py clean.docx out_dir
Figures are taken in order from FIGS (copied into out_dir/Figure by the caller)."""
import re, sys
import docx
from docx.oxml.ns import qn

FIGS = ["fig1_framework_en.jpg", "fig_datasets_en.jpg", "fig_pipeline_en.jpg", "fig_architecture_en.jpg",
        "fig2_results_en.jpg", "fig6_taco_confusion_en.jpg", "fig7_label_budget_en.jpg"]
FIGW = [0.84, 0.9, 0.84, 0.9, 0.74, 0.72, 0.98]

PREAMBLE = r"""% Formatted using the Engineering Access V.2 LaTeX layout (ISSN 2730-4175). Generated from the v7 manuscript.
\documentclass[10pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[a4paper,top=2.5cm,bottom=2.5cm,left=1.5cm,right=1.5cm]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{fancyhdr}
\usepackage{url}
\usepackage{array}
\usepackage{cite}
\usepackage[labelsep=period,font=small,labelfont=bf]{caption}
\captionsetup[figure]{name=Fig.}
\usepackage[colorlinks=true, linkcolor=blue, urlcolor=blue, citecolor=blue]{hyperref}
\usepackage{times}
\renewcommand{\thesubsection}{\normalfont\textit{\Alph{subsection}.}}
\setlength{\belowcaptionskip}{4pt}
\setlength{\emergencystretch}{1.5em}
\renewcommand{\topfraction}{0.85}
\renewcommand{\textfraction}{0.10}
\renewcommand{\floatpagefraction}{0.85}
\setlength{\textfloatsep}{12pt plus 2pt minus 2pt}
\setlength{\intextsep}{12pt plus 2pt minus 2pt}
\setlength{\floatsep}{12pt plus 2pt minus 2pt}
\pagestyle{fancy}
\fancyhead[L]{\textbf{ENGINEERING ACCESS, VOL. X, NO. X, MM-MM 20XX}}
\fancyhead[R]{\thepage}
\fancyfoot[C]{}

\begin{document}

\begin{center}
\section*{%TITLE%}
\end{center}

\begin{center}
\textbf{Chontipan Plengvittaya$^{1,*}$}
\end{center}

\begin{center}
$^1$School of Information and Communication Technology, University of Phayao, Phayao 56000, Thailand\\
\vspace{0.25cm}
$^*$Corresponding Email: \url{chontipan.pl@up.ac.th}
\end{center}
\vspace{0.025cm}

\begin{flushleft}
\hrule
\vspace{0.15cm}
\centerline{Received Month Day, 20XX, Revised Month Day, 20XX, Accepted Month Day, 20XX, Published Month Day, 20XX}
\vspace{0.15cm}
\hrule
\end{flushleft}
\vspace{0.5cm}
"""

UNI = {"τ": r"$\tau$", "λ": r"$\lambda$", "≥": r"$\ge$", "≤": r"$\le$", "±": r"$\pm$", "×": r"$\times$", "→": r"$\rightarrow$",
       "‖": r"$\|$", "·": r"$\cdot$", "≈": r"$\approx$", "∼": r"$\sim$", "−": r"$-$", "–": "--", "—": "---",
       "‘": "`", "’": "'", "“": "``", "”": "''", "…": r"\ldots{}", "\u00a0": "~", "∈": r"$\in$", "μ": r"$\mu$",
       "κ": r"$\kappa$", "α": r"$\alpha$", "²": r"$^2$", "⁻": r"$^-$", "≠": r"$\neq$", "√": r"$\surd$"}


import re as _re
def ieee_ital(t):
    """IEEE style: italicise the journal / proceedings / report title that follows the quoted article title."""
    m = _re.search(r"(,'' (?:in )?)(.+?)(, (?:vol\.|no\.|pp\.|p\.|\d{4}|Stanford|Bangkok))", t)
    if m:
        return t[:m.start(2)] + "\\textit{" + m.group(2) + "}" + t[m.end(2):]
    m = _re.match(r"([^,]+, )(.+?)(\. Bangkok)", t)   # report without quoted title
    if m:
        return m.group(1) + "\\textit{" + m.group(2) + "}" + t[m.end(2):]
    return t

def esc(s):
    out = []
    for ch in s:
        if ch in "&%$#_{}":
            out.append("\\" + ch)
        elif ch == "\\":
            out.append(r"\textbackslash{}")
        elif ch == "~":
            out.append(r"\textasciitilde{}")
        elif ch == "^":
            out.append(r"\textasciicircum{}")
        elif ch in UNI:
            out.append(UNI[ch])
        else:
            out.append(ch)
    s = "".join(out)
    s = re.sub(r'"([^"]*)"', r"``\1''", s)
    return s


def cites(s):
    """[n], [n], [m] and [n]--[m] (already escaped) -> \\cite{}"""
    def expand(m):
        nums = []
        for part in re.findall(r"\[(\d+)\](?:--\[(\d+)\])?", m.group(0)):
            a = int(part[0]); b = int(part[1]) if part[1] else a
            nums += list(range(a, b + 1))
        return r"~\cite{" + ",".join(f"r{n}" for n in nums) + "}"
    return re.sub(r"\s?\[\d+\](?:--\[\d+\])?(?:,\s*\[\d+\](?:--\[\d+\])?)*", expand, s)


def ptext(p):
    """paragraph text with italic runs marked (only for runs that are italic while the paragraph is not)."""
    runs = [r for r in p.runs]
    all_it = all(r.italic for r in runs if r.text.strip()) if runs else False
    out = []
    for r in runs:
        t = esc(r.text)
        if r.font.superscript and t.strip():
            t = r"\textsuperscript{" + t + "}"
        elif r.font.subscript and t.strip():
            t = r"\textsubscript{" + t + "}"
        elif r.italic and not all_it and t.strip():
            t = r"\textit{" + t + "}"
        out.append(t)
    return "".join(out).replace(r"}\textit{", "")


def table_tex(tbl, caption, label, note):
    rows = [[c.text for c in r.cells] for r in tbl.rows]
    # dedupe merged cells python-docx repeats
    n = max(len(r) for r in rows)
    grid = [int(g.get(qn("w:w"))) for g in tbl._tbl.tblGrid.findall(qn("w:gridCol"))]
    tot = sum(grid) or 1
    spec = "".join(r">{\raggedright\arraybackslash}p{%.3f\linewidth}" % (0.97 * g / tot - 0.014) for g in grid[:n])
    lines = [r"\begin{table}[htbp]", r"\centering", r"\caption{" + caption + "}", r"\label{" + label + "}",
             r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{" + spec + "}", r"\hline"]
    for i, r in enumerate(rows):
        cells = [cites(esc(c.strip())) for c in r] + [""] * (n - len(r))
        if i == 0:
            cells = [r"\textbf{" + c + "}" for c in cells]
        lines.append(" & ".join(cells) + r" \\")
        if i == 0:
            lines.append(r"\hline")
    lines += [r"\hline", r"\end{tabular}"]
    if note:
        lines.append(r"\par\vspace{2pt}\begin{minipage}{0.97\linewidth}\scriptsize " + note + r"\end{minipage}")
    lines.append(r"\end{table}")
    return "\n".join(lines)


def main(src, outdir):
    d = docx.Document(src)
    els = list(d.element.body.iterchildren())
    P = lambda el: docx.text.paragraph.Paragraph(el, d)
    out, bib, i, fig_i, tab_i = [], [], 0, 0, 0
    title = None; state = "front"; items = []

    def flush_items():
        if items:
            out.append("\\begin{itemize}\n" + "\n".join(r"\item " + x for x in items) + "\n\\end{itemize}")
            items.clear()

    while i < len(els):
        el = els[i]
        if el.tag == qn("w:tbl"):
            raise SystemExit("table without caption at element %d" % i)
        if el.tag != qn("w:p"):
            i += 1; continue
        p = P(el); raw = p.text; txt = raw.strip()
        has_img = bool(el.findall(".//" + qn("w:drawing")))
        bold = any(r.bold for r in p.runs if r.text.strip())
        ital = all(r.italic for r in p.runs if r.text.strip()) if p.runs and txt else False
        if title is None:
            title = esc(txt); i += 1; continue
        if state == "front":
            if txt == "Abstract":
                i += 1; ab = cites(ptext(P(els[i])))
                out.append(r"\noindent\textbf{Abstract.} \textit{" + ab + "}\n\n\\vspace{0.15cm}")
                i += 1; continue
            if txt.startswith("Keywords:"):
                out.append(r"\noindent\textbf{Keywords:} " + esc(txt.split(":", 1)[1].strip()) + "\n\\vspace{0.25cm}")
                state = "body"
            i += 1; continue
        if has_img:
            flush_items()
            cap = P(els[i + 1]).text.strip(); assert cap.startswith("Fig."), cap
            cap = re.sub(r"^Fig\. \d+\.\s*", "", cap)
            out.append("\\begin{figure}[htbp]\n\\centering\n\\includegraphics[width=%.2f\\textwidth]{Figure/%s}\n\\caption{%s}\n\\label{fig:%d}\n\\end{figure}"
                       % (FIGW[fig_i], FIGS[fig_i], cites(esc(cap)), fig_i + 1))
            fig_i += 1; i += 2; continue
        if re.match(r"^Table \d+\.", txt) and els[i + 1].tag == qn("w:tbl"):
            flush_items()
            cap = cites(esc(re.sub(r"^Table \d+\.\s*", "", txt)))
            tbl = docx.table.Table(els[i + 1], d)
            note = None; j = i + 2
            if j < len(els) and els[j].tag == qn("w:p") and P(els[j]).text.strip().startswith("Note:"):
                note = cites(ptext(P(els[j]))); j += 1
            tab_i += 1
            out.append(table_tex(tbl, cap, "tab:%d" % tab_i, note))
            i = j; continue
        if not txt:
            i += 1; continue
        if txt == "References":
            flush_items(); state = "refs"; i += 1; continue
        if state == "refs":
            m = re.match(r"^\[(\d+)\]\s*(.*)$", txt)
            if m:
                bib.append(r"\bibitem{r%s}" % m.group(1) + "\n" + ieee_ital(esc(m.group(2))))
            i += 1; continue
        if bold and re.match(r"^\d+\.\s", txt):
            flush_items(); out.append(r"\section{" + esc(re.sub(r"^\d+\.\s*", "", txt)) + "}"); i += 1; continue
        if bold and txt == "Acknowledgements":
            flush_items(); out.append(r"\section*{Acknowledgements}"); i += 1; continue
        if ital and re.match(r"^[A-H]\.\s", txt):
            flush_items(); out.append(r"\subsection{\normalfont\textit{" + esc(re.sub(r"^[A-H]\.\s*", "", txt)) + "}}"); i += 1; continue
        if txt.startswith("\tsi") or txt.startswith("si = "):
            flush_items()
            out.append(r"\begin{equation}" + "\n" + r"s_i = \frac{\mathbf{e}_i \cdot \mathbf{e}_{i+1}}{\|\mathbf{e}_i\|_2\, \|\mathbf{e}_{i+1}\|_2} \ge \tau" + "\n" + r"\end{equation}")
            i += 1; continue
        if txt.startswith("• "):
            body = cites(ptext(p)).lstrip()
            body = re.sub(r"^•\s*", "", body)
            items.append(body); i += 1; continue
        flush_items()
        out.append(cites(ptext(p)).strip())
        i += 1
    flush_items()
    tex = PREAMBLE.replace("%TITLE%", title) + "\n" + "\n\n".join(out) + "\n\n" + \
        "\\begin{thebibliography}{99}\n\\small\n\\raggedright\n\\setlength{\\itemsep}{1pt}\n\\setlength{\\parsep}{0pt}\n" + \
        "\n".join(bib) + "\n\\end{thebibliography}\n\n\\end{document}\n"
    tex = tex.replace("Paper/Cardboard", "Paper/\\allowbreak Cardboard")
    open(outdir + "/Main_EngineeringAccess.tex", "w", encoding="utf-8").write(tex)
    left = sorted(set(c for c in tex if ord(c) > 127))
    print("figures", fig_i, "tables", tab_i, "refs", len(bib), "non-ascii left:", "".join(left))


if __name__ == "__main__":
    main(*sys.argv[1:3])
