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

import CoreML
import Foundation

// Only for paced replay. The serial worker creates model instances and never
// predicts with them. Ownership passes once, through the locked mailbox.
final class Preparation: @unchecked Sendable {
    private let url: URL
    private let lane = DispatchQueue(label: "nano.prepare", qos: .utility)
    private let lock = NSLock()
    private var submitted = Set<Int>()
    private var ready = [Int:MLModel]()
    private var errors = [Int]()
    private var cost = [String:Double]()

    init(_ url: URL) { self.url=url }

    // Called by the single decoder thread. No wait for the load or prediction.
    func request(_ width: Int) {
        guard submitted.insert(width).inserted else { return }
        lane.async { [self] in
            autoreleasepool {
                let t = ProcessInfo.processInfo.systemUptime
                let result = try? DraftVerifier(url).model(width)
                let elapsed = ProcessInfo.processInfo.systemUptime-t
                lock.lock()
                if let model = result { ready[width]=model } else { errors.append(width) }
                cost[String(width)] = elapsed
                lock.unlock()
            }
        }
    }
    func take() -> [Int:MLModel] {
        lock.lock()
        defer { lock.unlock() }
        let result = ready
        ready.removeAll()
        return result
    }
    // Called once, after the final result has been made available.
    func drain() -> ([String:Double],[Int]) {
        lane.sync { }
        lock.lock()
        defer { lock.unlock() }
        return (cost, errors)
    }
}
