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

"""Offline integrity check, using only schema classes. Accept no extra files."""
import argparse
from pathlib import Path
import sys
root = Path(__file__).resolve().parent
sys.path.insert(0,str(root/'reproduce'))
import fingerprint as fp

def verify(path):
    reference = root/'preview-reference.json'
    fp.require(fp.record(reference)['sha256']=='6a42ac40550fe07f4045f3f528fc3c29871234ee4b3b34477efcd0742b89ac0e',
               'changed candidate reference')
    fp.compare(fp.inspect(path), fp.read_json(reference))
    print("PASS 17 preview files, normalized graphs and exact weights")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('model',type=Path)
    verify(parser.parse_args().model)
