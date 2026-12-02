# AirCue benchmark paper

Two-column IEEE conference paper (`IEEEtran`) reporting the LLM benchmark in
`results/llm_benchmark/full_2026-12-02/`.

Build (pdflatex + bibtex), e.g. on Overleaf or a local TeX Live / MiKTeX:

```
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

- `tables/` and `figures/` are generated from `results/llm_benchmark/full_2026-12-02/summary.json`.
- The 34-item audit labels are a draft and must be verified by a Hindi-speaking author before submission.
