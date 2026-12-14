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

// Single-window timed, independent full decodes. The real-time preview is a separate binary.
import Foundation
import Darwin
import CryptoKit

private struct Input: Decodable {
    let id: String
    let file: String
    let frames: Int
    let lang: String
    let sha256: String
}

private func now() -> Double { ProcessInfo.processInfo.systemUptime }

private func emit(_ event: String, _ fields: [String:Any]) throws {
    var row = fields
    row["event"] = event
    var vm = task_vm_info_data_t()
    var n = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<integer_t>.stride)
    let rc = withUnsafeMutablePointer(to: &vm) { ptr in
        ptr.withMemoryRebound(to: integer_t.self, capacity: Int(n)) {
            task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &n)
        }
    }
    guard rc == KERN_SUCCESS else { throw ExampleError("footprint") }
    row["metrics"] = ["peak_MiB":Double(vm.ledger_phys_footprint_peak) / 1048576,
                      "thermal":Double(ProcessInfo.processInfo.thermalState.rawValue)]
    var data = try JSONSerialization.data(withJSONObject: row, options: [.sortedKeys,.withoutEscapingSlashes])
    data.append(10)
    try FileHandle.standardOutput.write(contentsOf: data)
}

private func run() throws {
    let args = CommandLine.arguments
    guard args.count == 4 else { throw ExampleError("expected assets compiled inputs") }
    let assets = URL(fileURLWithPath: args[1], isDirectory: true)
    let compiled = URL(fileURLWithPath: args[2], isDirectory: true)
    func url(_ name: String) -> URL { compiled.appendingPathComponent(name + ".mlmodelc", isDirectory: true) }
    let clips = try JSONDecoder().decode([Input].self, from: Data(contentsOf: URL(fileURLWithPath: args[3])))
    guard !clips.isEmpty else { throw ExampleError("missing inputs") }
    try emit("start",["mode":"verbatim","timestamps":true,"requests":clips.count])
    let start=now()
    let vocabulary=try Vocabulary(directory: assets)
    let frontend=try Frontend(directory: assets)
    let recognizer=try Recognizer(directory: assets, encoderURL:url("CohereEncoder"), projectionURL:url("NanoCrossKV"),
                                  decoderURL:url("NanoDecoderStep"),boundaryURL:url("NanoBoundary"))
    try emit("load",["seconds":now()-start])
    for input in clips {
        try autoreleasepool {
            guard ProcessInfo.processInfo.thermalState.rawValue <= 1 else { throw ExampleError("thermal") }
            let wav=URL(fileURLWithPath:input.file)
            let sha=SHA256.hash(data:try Data(contentsOf:wav)).map { String(format:"%02x",$0) }.joined()
            let samples=try readWAV(wav)
            guard sha==input.sha256, samples.count==input.frames else { throw ExampleError("fixture") }
            let prompt=try vocabulary.prompt(input.lang)
            let t=now()
            let window=try Window(samples:samples.count)
            let mel=try frontend.features(samples,window:window)
            let (answer,heads)=try recognizer.decode(mel,window:window,prompt:prompt)
            let text=try vocabulary.transcript(answer.ids)
            let alignment=recognizer.timer.align(heads,words:vocabulary.timing.targets(text,language:input.lang))
            let compute=now()-t
            let words=try JSONSerialization.jsonObject(with: JSONEncoder().encode(alignment.words))
            try emit("item",["id":input.id,"lang":input.lang,"sha256":sha,"frames":samples.count,
                             "prompt":prompt,"seconds":compute,"text":text.text,"words":words,
                             "tokens":answer.ids.count,"capped":answer.truncated,
                             "alignment":alignment.status.rawValue,"timing_warning":alignment.warning != nil])
        }
    }
    try emit("done",["items":clips.count])
}

do { try run() }
catch {
    try? emit("failure",["error":String(describing:error)])
    exit(1)
}
