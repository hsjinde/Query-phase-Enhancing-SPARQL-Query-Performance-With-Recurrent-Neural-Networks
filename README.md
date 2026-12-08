# End-to-End Knowledge Graph Question Answering over DBpedia

An end-to-end **Knowledge Graph Question Answering (KGQA)** system that answers
natural-language questions by translating them into SPARQL queries and executing
them against [DBpedia](https://www.dbpedia.org/). Developed as a master's thesis
project and evaluated on the **LC-QuAD** and **QALD-7/8/9** benchmarks.

Given a question such as *“In which films did Julia Roberts as well as Richard
Gere play?”*, the system tags the semantic role of each token, links the tokens
to DBpedia entities / properties / classes, classifies the question into a SPARQL
structural template, generates and runs candidate queries, and filters the
results by the expected answer type.

## Pipeline

```
Question
   │
   ├─► Template classification   (BERT classifier ensemble + SVM)   → template code
   │
   ├─► ERC sequence tagging       (BiLSTM + CRF, GloVe or BERT)      → E / R / C / V tags
   │
   ├─► Token merge & parse        (lemmatize, POS, span-merge)       → Word objects
   │
   ├─► Role extraction            (group tokens by tag)              → E, R, RR, C lists
   │
   ├─► URI resolution             (DBpedia SPARQL + local SQLite)    → DBpedia URIs
   │
   ├─► SPARQL generation          (template → triple patterns)       → candidate queries
   │
   └─► Answer-type filtering      (Boolean/Number/Person/Place/…)    → final answers
```

**ERC tagging scheme:** each token is labelled with a role — `E` (named entity),
`R` (relation / property), `C` (class), `V` (query variable / question word),
plus combined tags (`ER`, `CR`, `RR`, …).

**Template codes:** the classifier emits a short code (e.g. `A`, `AAB`, `BBB`,
`D`), where each character maps to one triple-pattern builder in
[`SPARQLgeneration.py`](SPARQLgeneration.py). `D` denotes the boolean (`ASK`)
template.

**How the template is chosen ("Ensemble BR"):** the paper calls the template
classifier *Ensemble BR*. Concretely it is two stages:

1. **Binary Relevance (BR)** — one BERT binary classifier per positional
   sub-label (14 for LC-QuAD, 13 for QALD-7; `model/<dataset>/Bert_*.h5`), each
   giving the probability that its sub-label (e.g. `A`, `f`, `J`) is present.
2. **SVM** — a scikit-learn SVM (`model/LCQUAD/svm_LCQUAD`, loaded with
   `joblib`) takes that probability vector and predicts **one index into a fixed
   list of label combinations** (`dictionary` in `EndtoEnd.py`: 21 templates for
   LC-QuAD; 14 for QALD-7 in `QA_withDBpedia.py`).

So the second stage is a multi-class classifier over combinations seen in
training (label-powerset style on top of BR outputs), not a multi-label output.
It cannot produce a template that is not in `dictionary`. The positional
sub-labels (`AfJ`, `bfj`, …) are produced in the training repository by
`AutotagTarget.py`; `ORG_dictionary` in `QA_withDBpedia.py` lists them, and
`dictionary` holds the same combinations rewritten as triple types (`AfJ` →
`AbC`), which is what `SPARQLgeneration` consumes.

## Repository layout

| Path | Purpose |
|------|---------|
| `EndtoEnd.py` | Main pipeline entry point (LC-QuAD end-to-end run) |
| `QA_withDBpedia.py` | Pipeline entry point for the QALD datasets |
| `ERC_Tagger.py`, `CRF.py` | BiLSTM+CRF semantic-role tagger |
| `Preprocessor*.py`, `Word.py`, `CaculateEntityTag.py` | Tokenization, lemmatization, tag merging |
| `EntityFinder.py`, `AnswerTypeExtractor.py` | Role extraction & answer-type inference |
| `DBpediaQueries.py`, `LocalDbrMatcher.py` | DBpedia SPARQL + local SQLite URI resolution |
| `SPARQLgeneration.py` | Template-driven SPARQL query construction |
| `end2end/end2end_eval.py` | QALD-style Precision / Recall / F1 scorer (exact answer-set match) |

> **Note:** trained models, embeddings, dictionaries and datasets (≈26 GB) are
> **not** included in this repository — they exceed GitHub's file-size limits and
> are excluded via `.gitignore`. The expected local layout is `model/`, `data/`,
> `Embedding/`, `SQLite/`, `tagger/`, and `answer/`. See
> [`CLAUDE.md`](CLAUDE.md) for the full architecture and data-layout reference.

## Setup

Runs on **Python 3.9 (CPU)**. The deep-learning dependencies are 2022-era and
version-sensitive; the pinned set in `requirements.txt` was verified to run
end-to-end. Using [uv](https://github.com/astral-sh/uv):

```bash
uv venv --python 3.9
uv pip install -r requirements.txt

# One-time NLTK data
uv run python -c "import nltk; [nltk.download(p) for p in ('punkt','punkt_tab','wordnet','omw-1.4','averaged_perceptron_tagger','averaged_perceptron_tagger_eng')]"
```

(Plain `pip install -r requirements.txt` into a Python 3.9 virtualenv works too.)

Running the pipeline additionally requires:
- network access to the public endpoint `http://dbpedia.org/sparql`, or set
  `DBPEDIA_SPARQL_ENDPOINT` to a fixed DBpedia snapshot (e.g. a self-hosted
  Virtuoso). The public endpoint changes over time, so answers and scores drift;
  record the endpoint and the date of each run.
- optional: `DBPEDIA_RESOLVE_REDIRECTS=1` makes entity linking follow
  `dbo:wikiPageRedirects` and expand `dbo:wikiPageDisambiguates` pages after the
  SQLite lookup (the extra step from the 2018 predecessor system). It is off by
  default so results stay comparable with the thesis experiments.
- the trained models and local dictionaries in place (see note above)

## Usage

Scripts run from the repository root (paths are resolved relative to it):

```bash
python EndtoEnd.py            # LC-QuAD end-to-end pipeline
python QA_withDBpedia.py      # QALD pipeline
python end2end/end2end_eval.py LCQUADendtoend.xlsx   # score a produced result spreadsheet
```

`EndtoEnd.py` is an interactive prompt; in `QA_withDBpedia.py` the questions to
run and the output filename are configured inline in `main()`.

### Evaluation

`end2end/end2end_eval.py` scores a result spreadsheet the way QALD does:

- gold and system answers are normalised (prefixes such as `dbr:` expanded,
  literal datatypes dropped, numbers and booleans canonicalised) and compared
  as **sets with exact matching**, so precision and recall are always within
  `[0, 1]`;
- `P = |gold ∩ system| / |system|`, `R = |gold ∩ system| / |gold|`; both empty
  scores 1, only one empty scores 0;
- questions whose gold answer is `Unapplicable` are skipped (and counted in
  `Skipped`); pass `--keep-unapplicable` to score them as empty gold;
- the reported numbers are macro averages over the scored questions.

```bash
python end2end/end2end_eval.py LCQUADendtoend.xlsx --out per_question.xlsx
python end2end/end2end_eval.py QALDend2end.xlsx --sheet Glove-QALD8 --pred-col "system answer"
python end2end/end2end_eval.py LCQUADendtoend.xlsx --legacy   # old lenient matching, for comparison only
```

Earlier versions counted a gold answer as correct when it was a substring of,
or fuzzily similar to (`difflib` ratio > 0.9), any system answer, without
one-to-one matching. That could give precision above 1 and credit wrong
answers (e.g. gold `dbr:Paris` vs system `dbr:Paris_Hilton`). End-to-end
numbers produced with the old scorer are therefore optimistic; `--legacy`
reproduces them for comparison. `newi_end2end_eval.py` now uses the same
scorer and only defaults to the `system answer` column.

### Quick demo

[`demo.py`](demo.py) runs the full pipeline on a couple of sample questions and
prints each stage (semantic roles → linked URIs → template → answer):

```bash
uv run python demo.py
```

Actual output (querying live DBpedia):

```
問句: What is the capital of Japan?
模板: A
實體: {'Japan': '<http://dbpedia.org/resource/Japan>@'} | 屬性: ['capital'] | 類別: {}
答案型別: Thing
>>> 答案: ['http://dbpedia.org/resource/Tokyo']

問句: Who is the wife of Barack Obama?
模板: A
實體: {'Barack Obama': '<http://dbpedia.org/resource/Barack_Obama>@'} | 屬性: ['wife'] | 類別: {}
答案型別: Person or Organization
>>> 答案: [... 'http://dbpedia.org/resource/Michelle_Obama' ...]
```

## Datasets

- **LC-QuAD** — Large-Scale Complex Question Answering Dataset
- **QALD-7 / 8 / 9** — Question Answering over Linked Data challenge sets

## Tech stack

TensorFlow / Keras · TensorFlow Addons (CRF) · HuggingFace Transformers
(`bert-base-cased`) · GloVe embeddings · scikit-learn · NLTK · SPARQLWrapper ·
SQLite · pandas
