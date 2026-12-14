// Copyright 2026 Whisper Notes
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

import Foundation

/// Called on the one serial prediction queue. Preparation is separate and never blocks a tick.
final class PreviewPlan {
    private let policy: String
    private let background: Preparation?
    private let verifier: DraftVerifier?

    init(policy: String, decoderURL: URL) throws {
        guard ["base","dual","single","short"].contains(policy) else {
            throw ExampleError("Unknown preview plan")
        }
        self.policy = policy
        background = policy == "base" ? nil : Preparation(decoderURL)
        verifier = policy == "base" ? nil : DraftVerifier(decoderURL)
    }

    func prepare(_ tokens: Int) {
        guard let background, tokens >= 4 else { return }
        switch policy {
        case "single": background.request(128)
        case "short": background.request(48)
        default:
            background.request(48)
            if tokens >= 24 { background.request(128) }
        }
    }

    func partial(engine: Recognizer, mel: [Float], window: Window, prompt: [Int],
                 prior: [Int]) throws -> ((ids: [Int], accepted: Int, capped: Bool), Int) {
        var lane = 0
        if let background, let verifier {
            verifier.adopt(background.take())
            if prior.count >= 4 {
                if verifier.isReady(128) && (policy == "single" || prior.count > 42) {
                    lane = 128
                } else if verifier.isReady(48) {
                    lane = 48
                }
            }
        }
        let answer = try engine.partial(mel,window:window,prompt:prompt,prior:prior,
                                        verifier:lane == 0 ? nil : verifier, width:lane)
        return (answer,lane)
    }

    func drain() -> ([String:Double],[Int]) {
        background?.drain() ?? ([:], [])
    }
}
