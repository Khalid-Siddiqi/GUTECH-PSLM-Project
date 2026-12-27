# Presentation

Beamer deck for **The last connected person**.

Group: Adil, Khalid Khurshid Siddiqui, and Syed Taloot Munim.

## Build

From this folder:

```bash
pdflatex main.tex
pdflatex main.tex
```

The second run fills in the total slide count. The PDF is `main.pdf`.

`make_figures.py` redraws the charts used in the deck. Run it only if the project tables change:

```bash
python make_figures.py
```

Speaker notes are in the source. They stay hidden unless you add `\setbeameroption{show notes}` before `\begin{document}`.

## Suggested split

1. Adil: title through hunger and the food basket
2. Khalid Khurshid Siddiqui: digital gaps, disconnection, the broker household, and health information
3. Syed Taloot Munim: consumption rank, durable ladder, model, retrieval, and the close

The main run is 17 slides. Backup slides follow for questions.
