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

"""Create the three non-alignment assets from public model inputs."""
import json
from pathlib import Path
import shutil

import numpy as np


def mel_filters():
    """Area-normalized triangular filters on the Slaney mel scale."""
    bins = np.arange(257) * 16000 / 512
    step = np.log(6.4) / 27
    m = np.linspace(0, 15 + np.log(8) / step, 130)
    edges = np.where(m < 15, m * 200 / 3, 1000 * np.exp(step * (m - 15)))
    lo, mid, hi = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    weights = np.minimum((bins - lo) / (mid - lo), (hi - bins) / (hi - mid))
    return np.array(np.maximum(0, weights) * 2 / (hi - lo), dtype="<f4")


def create(source, out):
    def read(name):
        return json.loads((source / name).read_bytes())

    cfg = read("config.json")
    p = read("processor_config.json")
    vocab = read("tokenizer.json")["model"]["vocab"]
    decoder, align = cfg["decoder_config"], cfg["alignment_head_config"]
    slots = p["prompt_slots"]
    lang = {k: vocab[f"<|{k}|>"] for k in slots["language"]["values"]}
    lang["auto"] = vocab["<|" + slots["language"]["auto"] + "|>"]
    tokens = dict(languages=lang,
                  transcript_modes={m: vocab[f"<|{m}|>"] for m in slots["transcript_mode"]["values"]},
                  **{k: cfg[k + "_token_id"] for k in ("pad", "eos", "bos")})
    if [vocab[k] for k in p["prompt_template"][:4]] != [13764, 7, 4, 5]:
        raise ValueError("unexpected prompt")
    timing = dict(ctc_classes=align["vocab_size"], blank=align["vocab_size"] - 1,
                  ctc_vocab="ctc_vocab.json",
                  **{k: p["word_" + k] for k in ("boundary_window_frames",
                                                 "boundary_min_duration_frames",
                                                 "boundary_penalty")})

    def window(seconds):
        return dict(seconds=seconds, mel_frames=seconds * 100 + 1,
                    encoder_frames=seconds * 100 // 8 + 1)

    names = dict(encoder="CohereEncoder", decoder_step="NanoDecoderStep",
                 cross_kv="NanoCrossKV", timing_heads="NanoBoundary")
    files = {k: {"file": v + ".mlmodelc"} for k, v in names.items()}
    meta = dict(files=files, model_id="nano", sample_rate=16000, **window(35),
                windows=[window(t) for t in (5, 15, 35)], tokens=tokens, timing=timing,
                tokenizer="tokenizer.json",
                decoder=dict(layers=decoder["num_hidden_layers"], heads=decoder["num_attention_heads"],
                             kv_heads=decoder["num_key_value_heads"], head_dim=decoder["head_dim"],
                             cache_length=352, vocab_size=decoder["vocab_size"]))
    (out / "cohere_v2.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(source / "tokenizer.json", out / "tokenizer.json")
    mel_filters().tofile(out / "mel_filters.bin")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    output = root / "assets"
    output.mkdir()
    create(root / "source", output)
