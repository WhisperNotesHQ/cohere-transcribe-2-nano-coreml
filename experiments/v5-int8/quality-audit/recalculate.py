# Copyright 2026 Whisper Notes
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Recompute the two Nano v5 decoder quality panels with the Python standard library."""
import argparse
import csv
import hashlib
import io
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SOURCE_SHA256 = "1f090098acdd045a588a42fd8ea40d6c8291d57b997388c9ae8debdbd68b46ea"
ARMS = ("control", "ffn", "all")
FLAGS = ("text", "ids", "words", "times")
SCORES = ("corpus", "metric", "ref_units", "fp16_edits")
LANGS = "de el en es fr it ja ko nl pl pt vi zh".split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def comparison_fields(arm):
    return [arm + "_" + name + "_equal" for name in FLAGS]


def project_source(path):
    """For custodians of the original receipt. Join by source keys before anonymizing."""
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SOURCE_SHA256, "unexpected source digest")
    arms = {("official", "original"): {}, ("original", "ffn"): {}, ("original", "all"): {}}
    for item in csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")):
        if item["primer"] != "0" or item["panel"] not in ("B544", "U28"):
            continue
        series = arms[item["baseline"], item["trial"]]
        key = (item["panel"], item["group"], item["id"])
        require(key not in series, "duplicate source key")
        series[key] = item
    control, ffn, full = arms.values()
    require(len(control) == 572 and control.keys() == ffn.keys() == full.keys(),
            "source panel mismatch")
    selected = []
    for key, ref in control.items():
        fields = [ref["panel"], ref["lang"]]
        for series in (control, ffn, full):
            row = series[key]
            require(all(row[k] == ref[k] for k in ("lang", "corpus", "metric", "ref_units")),
                    "source scoring mismatch")
            require(row["baseline_edits"] == ref["trial_edits"], "source FP16 mismatch")
            fields.extend(row[k] for k in ("text_equal", "ids_equal",
                                          "word_labels_equal", "word_times_equal"))
            if series is control:
                fields.extend(row[k] for k in ("corpus", "metric", "ref_units", "trial_edits"))
            else:
                fields.extend((row["trial_edits"], row["delta_edits"]))
        selected.append(",".join(fields))
    return sorted(selected)


def read_pairs(source):
    columns = ["row", "panel", "lang"] + comparison_fields("control") + list(SCORES)
    for arm in ("ffn", "all"):
        columns.extend(comparison_fields(arm) + [arm + "_edits", arm + "_delta"])
    with (ROOT / "pairs.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == columns, "unexpected columns")
        rows = list(reader)
    expected = Counter({("B544", lang, "fleurs"): 40 for lang in LANGS})
    expected["B544", "en", "ls-other"] = 24
    expected.update({("U28", lang, ""): 2 for lang in LANGS + ["ar"]})
    require(Counter((r["panel"], r["lang"], r["corpus"]) for r in rows) == expected,
            "incorrect panel or language counts")
    for i, row in enumerate(rows, 1):
        require(None not in row and None not in row.values() and row["row"] == f"{i:03}",
                f"invalid row {i}")
        for arm in ARMS:
            text, ids, words, times = (row[k] for k in comparison_fields(arm))
            require({text, ids, words, times} <= {"0", "1"}, f"invalid flag at {i}")
            require(times == "0" or words == "1", f"times without matching labels at {i}")
            if arm == "control":
                require(text == ids == words == times == "1", f"FP16 control drift at {i}")
            if arm != "control" and row["panel"] == "B544":
                base, trial = int(row["fp16_edits"]), int(row[arm + "_edits"])
                require(min(base, trial) >= 0 and trial - base == int(row[arm + "_delta"]),
                        f"incorrect edit counts at {i}")
                require(text == "0" or base == trial, f"same text with different edits at {i}")
        if row["panel"] == "B544":
            metric = "CER" if row["lang"] in ("ja", "ko", "zh") else "WER"
            require(row["metric"] == metric and int(row["ref_units"]) > 0,
                    f"invalid scoring units at {i}")
        else:
            require(not any(row[k] for k in SCORES + ("ffn_edits", "ffn_delta",
                                                       "all_edits", "all_delta")),
                    f"unexpected score for an upstream example at {i}")
    if source:
        require(project_source(source) == [",".join(r[k] for k in columns[1:]) for r in rows],
                "paired data differ from source projection")
    return rows


def changes(group, arm):
    text, ids, words, times = comparison_fields(arm)
    return (sum(r[text] == "0" for r in group), sum(r[ids] == "0" for r in group),
            sum(r[words] == "0" for r in group),
            sum(r[words] == "1" and r[times] == "0" for r in group))


def totals(group, arm):
    return tuple(sum(int(r[k]) for r in group)
                 for k in ("ref_units", "fp16_edits", arm + "_edits"))


def check_languages(rows):
    table = [["panel", "lang", "n", "changed_text", "changed_tokens", "changed_words",
              "shifts_if_same_words", "metric", "units", "fp16_edits", "int8_edits"]]
    for panel, lang in sorted({(r["panel"], r["lang"]) for r in rows}):
        group = [r for r in rows if (r["panel"], r["lang"]) == (panel, lang)]
        values = [panel, lang, len(group), *changes(group, "all")]
        values += [group[0]["metric"], *totals(group, "all")] if panel == "B544" else ["—"] * 4
        table.append(list(map(str, values)))
    with (ROOT / "languages.csv").open(encoding="utf-8", newline="") as stream:
        require(table == list(csv.reader(stream)), "37-matrix language table mismatch")


def report(rows):
    print("panel arm n changed_text changed_tokens changed_words shifts_if_same_words")
    for panel in ("B544", "U28"):
        group = [r for r in rows if r["panel"] == panel]
        for arm in ARMS:
            print(panel, arm, len(group), *changes(group, arm))
    print("arm metric n units FP16_edits INT8_edits better worse tied change_pp")
    for arm in ("ffn", "all"):
        for metric in ("WER", "CER"):
            group = [r for r in rows if r["metric"] == metric]
            units, base, trial = totals(group, arm)
            deltas = [int(r[arm + "_delta"]) for r in group]
            print(arm, metric, len(group), units, base, trial, sum(d < 0 for d in deltas),
                  sum(d > 0 for d in deltas), deltas.count(0), f"{100*(trial-base)/units:+.4f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="optional original sentences.csv for provenance")
    data = read_pairs(parser.parse_args().source)
    check_languages(data)
    report(data)
