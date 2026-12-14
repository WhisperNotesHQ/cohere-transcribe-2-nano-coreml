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

"""Independent BF16 checkpoint extraction for the Nano timing heads.
Only loaded tensors: aux_ctc.*. Never calls Core ML inference.
"""
from pathlib import Path
import hashlib, json, unicodedata
import torch
from torch import nn
from torch.nn import functional as F
from safetensors import safe_open

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
ROOT = Path(__file__).resolve().parent
SRC, OUT, CHECKS = ROOT.parent / 'source', ROOT/'out', ROOT/'checks'
SHA = 'bb5db01cc62986c11ea68c7e141ca95a262cc35b'
MELS = (3501, 501, 1501)
BLANK = 14964
WIDTH = 768
def digest(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def vocab():
    tok = json.loads((SRC/'tokenizer.json').read_text())
    by_id = tok['model']['vocab']
    special = {x['id'] for x in tok['added_tokens'] if x['special']}
    def normalize(p):
        if p.startswith('<0x') or p == '<unk>':
            return p
        if by_id[p] in special:
            return ''
        body = ''.join('.' if c in '.٫' else c.casefold() if unicodedata.category(c)[0] not in 'CPSZ' else ''
                       for c in unicodedata.normalize('NFKC',p))
        return ('▁' if p.startswith('▁') else '') + body if body else ''
    rows = list(dict.fromkeys(q for p in sorted(by_id, key=by_id.get) if (q:=normalize(p))))
    assert len(rows) == BLANK and rows[0] == '<unk>' and '▁' not in rows
    align = json.loads((SRC/'alignment_tokenizer/tokenizer.json').read_text())['model']['vocab']
    assert align['▁'] == BLANK
    assert all(rows[i]==p for p,i in align.items() if p!='▁')
    return rows

def weights():
    config = json.loads((SRC/'config.json').read_text())['alignment_head_config']
    assert (config['word_timestamp_layer'],config['word_boundary_layer'],config['hidden_size'],
            config['vocab_size'],config['kernel_size'],config['word_boundary_dilations'],
            config.get('hidden_act','gelu')) == (8,18,256,BLANK+1,5,[1,2,4,8],'gelu')
    with safe_open(SRC/'model.safetensors', framework='pt', device='cpu') as f:
        src = {k.removeprefix('aux_ctc.'): f.get_tensor(k) for k in f.keys() if k.startswith('aux_ctc.')}
    assert len(src)==33 and all(v.dtype==torch.bfloat16 and torch.isfinite(v).all() for v in src.values())
    return src

def ctc_rows(src):
    w = src['heads.8.net.1.weight']
    b = src['heads.8.net.1.bias']
    assert w.shape == (BLANK+1,WIDTH,1) and b.shape == (BLANK+1,)
    return torch.cat([w[:,:,0],b[:,None]],dim=1).contiguous()

class Residual(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.conv = nn.Conv1d(256,256,5,padding=2*d,dilation=d)
        self.pw = nn.Conv1d(256,256,1)
        self.norm = nn.GroupNorm(1,256)

    def forward(self, x, mask, count):
        # GroupNorm(1,C), population variance. Keep padding out of BOTH reductions.
        mu = (x * mask).sum((1,2), keepdim=True) / count
        centered = (x - mu) * mask
        var = (centered * centered).sum((1,2), keepdim=True) / count
        scale = torch.rsqrt(var + 1.0e-5) * self.norm.weight.view(1,-1,1)
        y = (centered * scale + self.norm.bias.view(1,-1,1)) * mask
        return x + self.pw(F.gelu(self.conv(y), approximate='none'))

class Boundary(nn.Module):
    def __init__(self, src):
        super().__init__()
        self.sub = nn.Parameter(torch.empty(8,256))
        self.enc_proj = nn.Linear(WIDTH,256)
        self.mel_proj = nn.Conv1d(128,256,5,padding=2)
        self.blocks = nn.ModuleList([Residual(d) for d in [1,2,4,8]])
        self.out = nn.Conv1d(256,2,1)
        self.load_state_dict({k.removeprefix('boundary_head.'): v.float() for k,v in src.items()
                              if k.startswith('boundary_head.')}, strict=True)
        self.requires_grad_(False).eval()

    def forward(self, boundary_hidden, features, feature_mask):
        x = self.enc_proj(boundary_hidden.float()).unsqueeze(2) + self.sub
        x = x.reshape(1,-1,256)[:,:features.shape[1]].transpose(1,2)
        x = x + self.mel_proj(features.transpose(1,2))
        mask = feature_mask.unsqueeze(1)
        count = (mask.sum(dim=2, keepdim=True) * 256.0).clamp_min(1.0)
        for block in self.blocks:
            x = block(x, mask, count)
        return self.out(x).transpose(1,2) * feature_mask.unsqueeze(2)

def synthetic(size, n):
    g = torch.Generator().manual_seed(7654 + n)
    inputs = torch.randn(1,size,128, generator=g)
    inputs[:,n:] = 0
    mask = (torch.arange(size)<n).unsqueeze(0).float()
    hidden = torch.randn(1,(size+7)//8,WIDTH,generator=g).half()
    return hidden, inputs, mask
