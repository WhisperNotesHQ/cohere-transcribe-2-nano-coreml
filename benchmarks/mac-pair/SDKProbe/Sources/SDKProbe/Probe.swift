import FluidAudio
import AVFoundation
import CoreML
import Darwin
import Foundation

struct Fixture: Decodable {
    let id: String
    let wav: String
    let lang: String
    let prompt: String
    let dur: Double
}

@main
struct Probe {
    static var t: Double { ProcessInfo.processInfo.systemUptime }
    static var cpu: Double {
        let c = Footprint.cpuTimes()
        return c.user + c.sys
    }
    static func metrics() -> [String: Any] {
        let fp = Footprint.currentAndPeakMB()
        var ru = rusage()
        getrusage(RUSAGE_SELF, &ru)
        var vm = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
        let kr = withUnsafeMutablePointer(to: &vm) { p in
            p.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        return [
            "peak_MiB":fp.peak, "footprint_MiB":fp.current,
            "rss_MiB":kr == KERN_SUCCESS ? Double(vm.resident_size) / 1_048_576.0 : -1,
            "peak_rss_MiB":Double(ru.ru_maxrss) / 1_048_576.0,
            "thermal":ProcessInfo.processInfo.thermalState.rawValue, "load1":Footprint.loadAvg1()
        ]
    }
    static func emit(_ event: String, _ fields: [String: Any]) throws {
        var row = fields
        row["metrics"] = metrics()
        row["event"] = event
        row["engine"] = "fluidinference-q8"
        var line = try JSONSerialization.data(withJSONObject: row, options: [.sortedKeys, .withoutEscapingSlashes])
        line.append(10)
        FileHandle.standardOutput.write(line)
    }
    static func main() async {
        do { try await run() }
        catch {
            try? emit("failure", ["error":String(describing:error)])
            exit(1)
        }
    }
    static func run() async throws {
        let args = CommandLine.arguments
        precondition(args.count == 4)
        let modelURL = URL(fileURLWithPath: args[1], isDirectory:true)
        let items = try JSONDecoder().decode([Fixture].self, from: Data(contentsOf: URL(fileURLWithPath:args[2])))
        precondition(items.count >= 2 && items.first?.id == "warm")
        try emit("start", ["phase":args[3], "model":"2.0-nano", "format":"q8",
                          "revision":"1f1364dd1aec55b3daca0e01cb2f1795b7ffa133",
                          "runtime":"e2097ea7cca9e1457c927d16e3aea97053f0e3b0",
                          "full_sdk":true, "window_policy":args[3] == "native-long" ? "sdk-automatic":"quiet-30","max_samples":args[3] == "native-long" ? 0:480000, "sample_rate_hz":16000, "transcript_mode":"verbatim"])
        let loadCPU = cpu, start = t
        let models = try await CoherePipeline.loadModels(
            encoderDir:modelURL, decoderDir:modelURL, vocabDir:modelURL, model:.transcribe2Nano)
        let elapsed = t-start, usedCPU = cpu-loadCPU
        guard models.encoderComputeUnits == .cpuAndNeuralEngine, models.decoderComputeUnits == .cpuAndNeuralEngine,
              models.alignment?.computeUnits == .cpuAndGPU else { throw CohereAsrError.invalidInput("Unexpected default compute units") }
        try emit("load", ["seconds":elapsed, "load_s":elapsed, "cpu_s":usedCPU, "phase":args[3],
                         "encoder":"cpuAndNeuralEngine", "decoder":"cpuAndNeuralEngine",
                         "decoder_variant":String(describing:models.decoderVariant), "alignment":"cpuAndGPU",
                         "cross_kv_loaded":models.crossKV != nil, "alignment_loaded":models.alignment != nil, "cache_slots":models.cacheLength])
        guard models.crossKV != nil, models.alignment != nil, String(describing:models.decoderVariant) == "v5" else {
            throw CohereAsrError.modelNotFound("Expected decoder v5 and the word-timing head")
        }
        let pipeline = CoherePipeline()
        for item in items {
            let lang = CohereAsrConfig.Language(rawValue:item.prompt)
            guard item.prompt == "auto" || lang != nil else {
                throw CohereAsrError.invalidInput("Unknown language")
            }
            let readStart = t
            let samples = try autoreleasepool {
                try AudioLoader.load16kMono(url: URL(fileURLWithPath:item.wav))
            }
            let readS = t-readStart
            guard abs(Double(samples.count)/16000 - item.dur) < 0.0001, samples.count > 0 else {
                throw CohereAsrError.invalidInput("Unexpected duration")
            }
            if item.id == "warm" {
                let c = cpu, st = t
                let result = try await pipeline.transcribe(audio:samples, models:models, language:lang, transcriptMode:.verbatim)
                let sec = t-st, cpuS = cpu-c
                let times: [[String:Any]] = (result.wordTimings ?? []).map { w in
                    ["text":w.word, "start":w.startTime, "end":w.endTime]
                }
                try emit("warm", ["id":"warm", "lang":item.lang, "text":result.text, "words":times, "word_count":result.wordTimings?.count ?? 0,
                                  "audio_s":item.dur, "seconds":sec, "cpu_s":cpuS, "capped_windows":result.cappedWindows])
                continue
            }
            try emit("clip", ["id":item.id, "rep":1, "lang":item.lang, "language":item.prompt, "audio_s":item.dur, "read_s":readS])
            let planCPU = cpu, planStart = t
            var ranges: [Range<Int>] = []
            var pos = 0
            if args[3] == "native-long" {
                ranges = [0..<samples.count]
                pos = samples.count
            }
            while pos < samples.count {
                let end = QuietWindows.quietChunkEnd(pos:pos, total:samples.count, maxClipSamples:30*16000) { Array(samples[$0]) }
                precondition(end > pos && end <= samples.count)
                ranges.append(pos..<end)
                pos = end
            }
            let planS = t-planStart
            var cpuS = cpu-planCPU
            var duration = planS
            var tokenCount = 0, capped = 0, wordCount = 0, alignmentErrors = 0
            var texts = [String]()
            var timingS = 0.0
            for (idx,range) in ranges.enumerated() {
                let c = cpu, st = t
                let part = Array(samples[range])
                let r: CoherePipeline.TranscriptionResult
                if args[3] == "native-long" {
                    r = try await pipeline.transcribeLong(audio:part, models:models, language:lang, transcriptMode:.verbatim)
                } else {
                    r = try await pipeline.transcribe(audio:part, models:models, language:lang, transcriptMode:.verbatim)
                }
                let sec = t-st, partCPU = cpu-c
                duration += sec
                cpuS += partCPU
                timingS += r.alignmentSeconds
                let offset = Double(range.lowerBound) / 16000
                let timed: [[String: Any]] = (r.wordTimings ?? []).map { word in
                    ["text":word.word, "start":word.startTime + offset, "end":word.endTime + offset]
                }
                tokenCount += r.tokenIds.count
                capped += r.cappedWindows
                wordCount += timed.count
                if !r.text.isEmpty { texts.append(r.text) }
                var row: [String: Any] = [
                    "id":item.id, "rep":1, "lang":item.lang, "index":idx,
                    "lo":range.lowerBound, "hi":range.upperBound, "seconds":sec, "cpu_s":partCPU,
                    "text":r.text, "words":timed, "capped_windows":r.cappedWindows,
                    "tokens":r.tokenIds.count, "gen_tokens":r.tokenIds.count, "cap":r.cappedWindows > 0, "encoder_s":r.encoderSeconds,
                    "internal_s":r.totalSeconds, "decoder_s":r.decoderSeconds, "timing_s":r.alignmentSeconds
                ]
                if let error = r.alignmentError { row["alignment_error"] = error; alignmentErrors += 1 }
                try emit("window", row)
            }
            let joinCPU = cpu, joinStart = t
            let text = texts.joined(separator: ["zh","ja"].contains(item.lang) ? "" : " ")
            duration += t-joinStart
            cpuS += cpu-joinCPU
            try emit("item", [
                "id":item.id, "rep":1, "lang":item.lang, "audio_s":item.dur, "seconds":duration,
                "cpu_s":cpuS, "text":text, "rtfx":item.dur / max(duration,0.000001), "word_count":wordCount,
                "windows":ranges.count, "read_s":readS, "plan_s":planS, "timing_s":timingS,
                "tokens":tokenCount, "capped_windows":capped, "alignment_errors":alignmentErrors, "align_errors":alignmentErrors, "language":item.prompt
            ])
        }
        try emit("done", ["items":items.count-1, "phase":args[3]])
    }
}
