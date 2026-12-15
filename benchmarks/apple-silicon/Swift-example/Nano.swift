// Copyright 2026 Whisper Notes. Licensed under the Apache License, Version 2.0.
// A serial, single-window Swift example using the decoder study sources.
import Foundation
import CoreML

// Shared with the decoder's first-token probe. This program does not report timing.
func stamp() -> Double { Double(DispatchTime.now().uptimeNanoseconds) / 1e9 }
var firstClock = 0.0
struct Hypothesis {
    let end: Double
    let text: String
    let tokens: Int
    let bucket: String
    let words: [(String, Double, Double)]
    let note: String
    let cap: Bool
    let protocolPhase: String
    let ids: [Int]
    let probabilities: [Float]
    let stages: [String: Double]
    let ctc: [[Double]]
}

private struct Output: Encodable {
    struct Word: Encodable {
        let text: String
        let start, end: Double
    }
    let index: Int
    let text, alignment: String
    let words: [Word]
}
private func decode(at root: URL, variant: String, language: String) throws -> (_ index: Int, _ samples: [Float]) throws -> Output {
    let model = root.appendingPathComponent("data/model")
    if variant == "candidate" {
        let runner = try Forward("b", root: root)
        _ = try runner.v.prompt(language)
        return { index, samples in
            let value = try runner.run(samples, language, true)
            guard !value.cap, value.note.isEmpty, value.protocolPhase != "unaligned" else {
                throw ExampleError("Candidate hit a token limit or could not align a clip")
            }
            let words = value.words.map { Output.Word(text: $0.0, start: $0.1, end: $0.2) }
            return Output(index: index, text: value.text, alignment: value.protocolPhase, words: words)
        }
    }
    func file(_ name: String) -> URL { model.appendingPathComponent(name + ".mlmodelc", isDirectory: true) }
    let vocab = try Vocabulary(directory: model)
    let prompt = try vocab.prompt(language)
    let frontend = try Frontend(directory: model)
    let engine = try Recognizer(directory: model, encoderURL: file("CohereEncoder"),
                                projectionURL: file("NanoCrossKV"), decoderURL: file("NanoDecoderStep"),
                                boundaryURL: file("NanoBoundary"))
    return { index, samples in
        let window = try Window(samples: samples.count)
        let mel = try frontend.features(samples, window: window)
        let (answer, heads) = try engine.decode(mel, window: window, prompt: prompt)
        guard !answer.truncated else { throw ExampleError("Original hit a token limit") }
        let transcript = try vocab.transcript(answer.ids)
        let timing = engine.timer.align(heads, words: vocab.timing.targets(transcript, language: language))
        guard (timing.warning ?? "").isEmpty, timing.status.rawValue != "unaligned" else {
            throw ExampleError("Original could not align a clip")
        }
        let words = timing.words.map { Output.Word(text: $0.text, start: $0.start, end: $0.end) }
        return Output(index: index, text: transcript.text, alignment: timing.status.rawValue, words: words)
    }
}

@main private enum Nano {
    static func transcribe(_ args: [String]) throws {
        guard args.count >= 4, ["original", "candidate"].contains(args[1]) else {
            throw ExampleError("Usage: nano original|candidate LANGUAGE INPUT.wav [INPUT.wav ...]")
        }
        let root = URL(fileURLWithPath: args[0]).resolvingSymlinksInPath().deletingLastPathComponent()
        let run = try decode(at: root, variant: args[1], language: args[2])
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        for (index, path) in args.dropFirst(3).enumerated() {
            try autoreleasepool {
                let samples = try readWAV(URL(fileURLWithPath: path))
                guard samples.allSatisfy({ $0.isFinite }) else { throw ExampleError("Nonfinite audio samples") }
                let out: Output
                if isDigitalSilence(samples) {
                    out = Output(index: index, text: "", alignment: "silence", words: [])
                } else {
                    firstClock = 0
                    out = try run(index, samples)
                }
                guard out.text.isEmpty || !out.words.isEmpty,
                      out.words.allSatisfy({ $0.start.isFinite && $0.end.isFinite && $0.end >= $0.start }) else {
                    throw ExampleError("Invalid word intervals")
                }
                var line = try encoder.encode(out)
                line.append(10)
                try FileHandle.standardOutput.write(contentsOf: line)
            }
        }
    }
    static func main() {
        do { try transcribe(CommandLine.arguments) }
        catch {
            let reason = (error as? ExampleError).map { String(describing: $0) } ?? "Could not read audio or load a model"
            FileHandle.standardError.write(Data(("nano: " + reason + "\n").utf8))
            exit(1)
        }
    }
}
