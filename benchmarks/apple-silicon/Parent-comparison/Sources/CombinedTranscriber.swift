// Modified by Whisper Notes, 2026-12-14. Optional sparse CTC, model function cache, mapped embeddings, contiguous K/V copy and vectorized probabilities. Serial use only.
// Based on typealias 1ed7600 and SYMPHONICS Swift code. See LICENSE and notices.
import Accelerate
import CoreML
import Foundation

/// Pure-ANE Core ML transcriber for Cohere Transcribe 2.0 Nano (1 window up to 35s).
///
/// Uses:
/// - 4-bucket Multifunction encoder (`encoder.mlmodelc`: `enc_2s`, `enc_6s`, `enc_16s`, `enc_35s`)
///   with fused cross-attention K/V outputs and layer-8 / layer-18 alignment taps
/// - Stateful Multifunction decoder (`decoder.mlmodelc`: `prefill_short`/`decode_short`, `prefill_full`/`decode_full`)
/// - Optional 4-bucket word-timestamp & word-boundary heads (`ctc_head.mlmodelc`, `boundary_head.mlmodelc`)
@available(macOS 15.0, iOS 18.0, *)
nonisolated public final class CombinedTranscriber {
    public enum Mode: String { case verbatim, clean }

    public struct Bucket {
        let name: String
        let tag: String
        let melFrames: Int
        let encFrames: Int
        let decoderMode: String
        let maxEnc: Int
    }

    public struct Result {
        public let text: String
        public let tokens: [Int]
        public let tokenProbs: [Float]
        public let words: [CohereWordTime]
        public let alignmentError: String?
        public let bucket: String
        public let timings: [String: Double]
    }

    public enum TranscribeError: Error, CustomStringConvertible {
        case tooLong(seconds: Double, limit: Double)
        case missingOutput(String)
        case unknownLanguage(String)
        public var description: String {
            switch self {
            case .tooLong(let s, let l): return String(format: "Audio window too long (%.1fs > %.1fs)", s, l)
            case .missingOutput(let n): return "Missing model output: \(n)"
            case .unknownLanguage(let l): return "Unsupported language: \(l)"
            }
        }
    }

    public let assets: CohereAssets
    public let decoderTokenizer: CohereDecoderTokenizer
    public let ctcEncoder: CohereCTCEncoder
    public let aligner: CohereAligner
    public let mel: CohereMelExtractor
    public let variantName: String

    public struct Options {
        let mapped: Bool
        let onDemand: Bool
        let bulk: Bool
        let vector: Bool
        let sparse: Bool
        init(_ arm: String) {
            mapped = "EFPYTGIJ".contains(arm)
            onDemand = "LFPYTGIJ".contains(arm)
            bulk = "PTGIJ".contains(arm)
            vector = "YTGIJ".contains(arm)
            sparse = "SELFPTYIJ".contains(arm)
        }
    }

    private let options: Options
    private let units: MLComputeUnits
    private let encoderURL, decoderURL, boundaryURL: URL
    private let ctcURL: URL?
    private let sparseHead: SparseProjection?
    private let mappedEmbeddings: Data?
    private let buckets: [Bucket]
    private var encoders: [String: MLModel]
    private var prefillModels: [String: MLModel]
    private var decodeModels: [String: MLModel]
    private var ctcHeads: [String: MLModel]
    private var boundaryHeads: [String: MLModel]
    private var decoderStates: [String: MLState]

    private let embedFP16: [Float16]  // [vocab * hidden] dequantized once at startup
    private let ropeCos: [MLMultiArray]
    private let ropeSin: [MLMultiArray]
    private let prefillSelfMask: MLMultiArray
    private let stepSelfMasks: [MLMultiArray]
    private let writeMasks: [MLMultiArray]
    private let keepMasks: [MLMultiArray]
    private let maxDecLen: Int

    public init(
        modelDirectory: URL,
        assetsDirectory: URL,
        ctcRowsFile: URL,
        options: Options,
        computeUnits: MLComputeUnits = .cpuAndNeuralEngine
    ) throws {
        let a = try CohereAssets(assetsDirectory: assetsDirectory, modelDirectory: modelDirectory)
        assets = a
        decoderTokenizer = CohereDecoderTokenizer(assets: a)
        ctcEncoder = try CohereCTCEncoder(assets: a)
        aligner = CohereAligner(assets: a)
        mel = CohereMelExtractor(melFilters: a.melFilters, nMel: a.nMel, nBins: a.nBins)
        let decLen = a.meta.maxLen
        maxDecLen = decLen

        // Parse variant name
        if let rawMeta = try? Data(contentsOf: modelDirectory.appendingPathComponent("decoder_meta.json")),
           let obj = try? JSONSerialization.jsonObject(with: rawMeta) as? [String: Any],
           let v = obj["variant"] as? String {
            variantName = v
        } else {
            variantName = modelDirectory.lastPathComponent
        }

        buckets = [
            Bucket(name: "enc_2s",  tag: "2s",  melFrames: 200,  encFrames: 25,  decoderMode: "short", maxEnc: 80),
            Bucket(name: "enc_6s",  tag: "6s",  melFrames: 600,  encFrames: 75,  decoderMode: "short", maxEnc: 80),
            Bucket(name: "enc_16s", tag: "16s", melFrames: 1600, encFrames: 200, decoderMode: "full",  maxEnc: 440),
            Bucket(name: "enc_35s", tag: "35s", melFrames: 3504, encFrames: 438, decoderMode: "full",  maxEnc: 440),
        ]

        self.options = options
        self.units = computeUnits
        encoderURL = try Self.resolveCompiledURL("encoder", in: modelDirectory)
        decoderURL = try Self.resolveCompiledURL("decoder", in: modelDirectory)
        boundaryURL = try Self.resolveCompiledURL("boundary_head", in: modelDirectory)
        ctcURL = options.sparse ? nil : try Self.resolveCompiledURL("ctc_head", in: modelDirectory)
        sparseHead = options.sparse ? try SparseProjection(data: Data(contentsOf: ctcRowsFile, options: .mappedIfSafe)) : nil
        encoders = [:]
        prefillModels = [:]
        decodeModels = [:]
        decoderStates = [:]
        ctcHeads = [:]
        boundaryHeads = [:]
        // Load INT8 row-wise embeddings (16.03 MB) -> dequantize once to FP16 lookup table
        let i8URL = modelDirectory.appendingPathComponent("embed_tokens_int8.bin")
        let f16URL = modelDirectory.appendingPathComponent("embed_tokens.f16.bin")
        let vocab = a.meta.vocab
        let hidden = a.meta.hidden
        if options.mapped {
            let data = try Data(contentsOf: i8URL, options: .mappedIfSafe)
            guard vocab == 16_384, hidden == 1024, data.count == vocab * (hidden + 2) else {
                throw CohereAssets.LoadError.invalid("Bad embedding dimensions")
            }
            mappedEmbeddings = data
            embedFP16 = []
        } else if FileManager.default.fileExists(atPath: i8URL.path) {
            mappedEmbeddings = nil
            let data = try Data(contentsOf: i8URL)
            let qCount = vocab * hidden
            let expectedBytes = qCount + vocab * 2
            guard data.count == expectedBytes else {
                throw CohereAssets.LoadError.invalid("embed_tokens_int8.bin size mismatch (\(data.count) != \(expectedBytes))")
            }
            var table = [Float16](repeating: 0, count: qCount)
            data.withUnsafeBytes { raw in
                let qPtr = raw.baseAddress!.assumingMemoryBound(to: Int8.self)
                let sPtr = raw.baseAddress!.advanced(by: qCount).assumingMemoryBound(to: Float16.self)
                for row in 0..<vocab {
                    let scale = Float(sPtr[row])
                    let base = row * hidden
                    for c in 0..<hidden {
                        table[base + c] = Float16(Float(qPtr[base + c]) * scale)
                    }
                }
            }
            embedFP16 = table
        } else {
            mappedEmbeddings = nil
            let data = try Data(contentsOf: f16URL)
            embedFP16 = data.withUnsafeBytes { Array($0.bindMemory(to: Float16.self)) }
        }

        // Precompute Decoder RoPE cos/sin [1, 1, 128, 1] fp16 for pos 0..<maxDecLen
        let headDim = a.meta.headDim
        var invFreq = [Float](repeating: 0, count: headDim / 2)
        for i in 0..<(headDim / 2) {
            invFreq[i] = 1.0 / powf(10000.0, Float(2 * i) / Float(headDim))
        }
        var cosArr: [MLMultiArray] = []
        var sinArr: [MLMultiArray] = []
        cosArr.reserveCapacity(decLen)
        sinArr.reserveCapacity(decLen)
        for pos in 0..<decLen {
            let c = try MLMultiArray(shape: [1, 1, NSNumber(value: headDim), 1], dataType: .float16)
            let s = try MLMultiArray(shape: [1, 1, NSNumber(value: headDim), 1], dataType: .float16)
            c.withUnsafeMutableBytes { cp, _ in
                s.withUnsafeMutableBytes { sp, _ in
                    let cb = cp.bindMemory(to: Float16.self)
                    let sb = sp.bindMemory(to: Float16.self)
                    for i in 0..<(headDim / 2) {
                        let f = Float(pos) * invFreq[i]
                        let cv = Float16(cosf(f))
                        let sv = Float16(sinf(f))
                        cb[i] = cv
                        cb[i + headDim / 2] = cv
                        sb[i] = sv
                        sb[i + headDim / 2] = sv
                    }
                }
            }
            cosArr.append(c)
            sinArr.append(s)
        }
        ropeCos = cosArr
        ropeSin = sinArr

        // Pre-allocate static causal prefill mask [1, 1, 6, decLen] fp16
        let maskVal = Float16(a.meta.maskValue)
        let pMask = try MLMultiArray(shape: [1, 1, 6, NSNumber(value: decLen)], dataType: .float16)
        pMask.withUnsafeMutableBytes { raw, _ in
            let p = raw.bindMemory(to: Float16.self)
            p.initialize(repeating: maskVal)
            for r in 0..<6 {
                let rowOff = r * decLen
                for c in 0...r { p[rowOff + c] = 0 }
            }
        }
        prefillSelfMask = pMask

        // Pre-allocate step self_mask [1, 1, 1, decLen] and write/keep masks [1, 1, decLen, 1]
        var sMasks: [MLMultiArray] = []
        var wMasks: [MLMultiArray] = []
        var kMasks: [MLMultiArray] = []
        sMasks.reserveCapacity(decLen)
        wMasks.reserveCapacity(decLen)
        kMasks.reserveCapacity(decLen)
        for pos in 0..<decLen {
            let sm = try MLMultiArray(shape: [1, 1, 1, NSNumber(value: decLen)], dataType: .float16)
            sm.withUnsafeMutableBytes { raw, _ in
                let p = raw.bindMemory(to: Float16.self)
                p.initialize(repeating: maskVal)
                for c in 0...pos { p[c] = 0 }
            }
            let wm = try MLMultiArray(shape: [1, 1, NSNumber(value: decLen), 1], dataType: .float16)
            wm.withUnsafeMutableBytes { raw, _ in
                let p = raw.bindMemory(to: Float16.self)
                p.initialize(repeating: 0)
                p[pos] = 1
            }
            let km = try MLMultiArray(shape: [1, 1, NSNumber(value: decLen), 1], dataType: .float16)
            km.withUnsafeMutableBytes { raw, _ in
                let p = raw.bindMemory(to: Float16.self)
                p.initialize(repeating: 1)
                p[pos] = 0
            }
            sMasks.append(sm)
            wMasks.append(wm)
            kMasks.append(km)
        }
        stepSelfMasks = sMasks
        writeMasks = wMasks
        keepMasks = kMasks
        if !options.onDemand {
            for b in buckets { encoders[b.name] = try Self.loadFunction(encoderURL, functionName: b.name, units: units) }
            for b in buckets { try ensureFunctions(b, timing: false) }
            for b in buckets { try ensureFunctions(b, timing: true) }
        }
    }

    // The owner serializes prediction and loading, just like use of MLState.
    private func ensureFunctions(_ b: Bucket, timing: Bool) throws {
        if encoders[b.name] == nil {
            encoders[b.name] = try Self.loadFunction(encoderURL, functionName: b.name, units: units)
        }
        let mode = b.decoderMode
        if decoderStates[mode] == nil {
            let pre = try Self.loadFunction(decoderURL, functionName: "prefill_\(mode)", units: units)
            let step = try Self.loadFunction(decoderURL, functionName: "decode_\(mode)", units: units)
            prefillModels[mode] = pre
            decodeModels[mode] = step
            decoderStates[mode] = step.makeState()
        }
        if timing && boundaryHeads[b.tag] == nil {
            if let url = ctcURL {
                ctcHeads[b.tag] = try Self.loadFunction(url, functionName: "ctc_\(b.tag)", units: units)
            }
            boundaryHeads[b.tag] = try Self.loadFunction(boundaryURL, functionName: "boundary_\(b.tag)", units: .cpuOnly)
        }
    }

    private func gather(_ ids: [Int], into output: MLMultiArray) throws {
        let hidden = assets.meta.hidden
        let vocab = assets.meta.vocab
        guard [1, 6].contains(ids.count), output.count == ids.count * hidden,
              ids.allSatisfy({ (0..<vocab).contains($0) }) else {
            throw CohereAssets.LoadError.invalid("Invalid embedding request")
        }
        try output.withUnsafeMutableBytes { dst, _ in
            let out = dst.bindMemory(to: Float16.self)
            if let mapped = mappedEmbeddings {
                try mapped.withUnsafeBytes { bytes in
                    let q = bytes.bindMemory(to: Int8.self)
                    for (i, id) in ids.enumerated() {
                        let scale = Float(bytes.loadUnaligned(fromByteOffset: hidden * vocab + id * 2, as: Float16.self))
                        guard scale.isFinite else { throw CohereAssets.LoadError.invalid("Non-finite embedding scale") }
                        for c in 0..<hidden { out[c * ids.count + i] = Float16(Float(q[id * hidden + c]) * scale) }
                    }
                }
            } else {
                for (i, id) in ids.enumerated() {
                    for c in 0..<hidden { out[c * ids.count + i] = embedFP16[id * hidden + c] }
                }
            }
        }
    }

    private static func resolveCompiledURL(_ name: String, in dir: URL) throws -> URL {
        let compiled = dir.appendingPathComponent("\(name).mlmodelc")
        if FileManager.default.fileExists(atPath: compiled.path) {
            return compiled
        }
        let pkg = dir.appendingPathComponent("\(name).mlpackage")
        guard FileManager.default.fileExists(atPath: pkg.path) else {
            throw CohereAssets.LoadError.missing(compiled.path)
        }
        let temp = try MLModel.compileModel(at: pkg)
        do {
            try FileManager.default.moveItem(at: temp, to: compiled)
            return compiled
        } catch {
            return temp
        }
    }

    private static func loadFunction(_ compiledURL: URL, functionName: String, units: MLComputeUnits) throws -> MLModel {
        let cfg = MLModelConfiguration()
        cfg.computeUnits = units
        cfg.functionName = functionName
        return try MLModel(contentsOf: compiledURL, configuration: cfg)
    }

    public func prompt(language: String?, mode: Mode) throws -> [Int] {
        let d = decoderTokenizer
        let lang: Int
        if let language {
            guard let id = d.languageTokens[language] else { throw TranscribeError.unknownLanguage(language) }
            lang = id
        } else {
            lang = d.languageTokens["unklang"] ?? d.id(of: "<|unklang|>") ?? 0
        }
        let fixed = ["<|startofcontext|>", "<|startoftranscript|>", "<|pnc|>", "<|\(mode.rawValue)|>"].compactMap { d.id(of: $0) }
        return [assets.meta.decoderStartTokenId] + fixed + [lang]
    }

    /// Transcribe a single 16kHz mono window (up to 35.0s).
    public func transcribe(
        samples: [Float],
        language: String?,
        mode: Mode = .verbatim,
        computeTimestamps: Bool = true
    ) throws -> Result {
        let limitSec = Double(buckets.last!.melFrames) * assets.hopSeconds
        let seconds = Double(samples.count) / 16000.0
        if seconds > limitSec + 0.05 {
            throw TranscribeError.tooLong(seconds: seconds, limit: limitSec)
        }

        var timings: [String: Double] = [:]
        func measure<T>(_ key: String, _ body: () throws -> T) rethrows -> T {
            let t0 = CFAbsoluteTimeGetCurrent()
            defer { timings[key] = CFAbsoluteTimeGetCurrent() - t0 }
            return try body()
        }

        // 1. Extract log-mel features and pick tightest static bucket
        let maxFrames = buckets.last!.melFrames
        let (rawFeats, validMelRaw) = measure("mel") { mel.extract(samples, maxFrames: maxFrames) }
        let bucket = buckets.first(where: { $0.melFrames >= max(validMelRaw, 1) }) ?? buckets.last!
        if options.onDemand { try measure("functions") { try ensureFunctions(bucket, timing: computeTimestamps) } }
        let tMel = bucket.melFrames
        let tEnc = bucket.encFrames
        let validMel = min(validMelRaw, tMel)

        // Subsampling output lengths: exact mirror of CohereAsrV2EncoderSubsamplingConv2D
        let l0 = validMel
        let l1 = (l0 + 2 - 3) / 2 + 1
        let l2 = (l1 + 2 - 3) / 2 + 1
        let l3 = (l2 + 2 - 3) / 2 + 1

        // Build FP16 encoder inputs
        let melF16 = try MLMultiArray(shape: [1, 1, NSNumber(value: tMel), 128], dataType: .float16)
        melF16.withUnsafeMutableBytes { dst, _ in
            let p = dst.bindMemory(to: Float16.self)
            p.initialize(repeating: 0)
            let copyCount = min(validMel, rawFeats.count / 128) * 128
            for i in 0..<copyCount { p[i] = Float16(rawFeats[i]) }
        }
        let m0 = try Self.makeBinaryMaskF16([1, 1, tMel, 1], valid: l0)
        let m1 = try Self.makeBinaryMaskF16([1, 1, tMel / 2, 1], valid: l1)
        let m2 = try Self.makeBinaryMaskF16([1, 1, tMel / 4, 1], valid: l2)
        let m3 = try Self.makeBinaryMaskF16([1, 1, tEnc, 1], valid: l3)
        let convMask = try Self.makeBinaryMaskF16([1, 1, 1, tEnc], valid: l3)
        let attnMask = try Self.makeAdditiveMaskF16([1, 1, 1, tEnc], valid: l3, maskVal: Float16(assets.meta.maskValue))

        // 2. Encoder pass (computes FastConformer + fused cross-KV + alignment taps)
        let encModel = encoders[bucket.name]!
        let encOut = try measure("encoder") {
            try encModel.prediction(from: MLDictionaryFeatureProvider(dictionary: [
                "mel": MLFeatureValue(multiArray: melF16),
                "mask_s0": MLFeatureValue(multiArray: m0),
                "mask_s1": MLFeatureValue(multiArray: m1),
                "mask_s2": MLFeatureValue(multiArray: m2),
                "mask_s3": MLFeatureValue(multiArray: m3),
                "attn_mask": MLFeatureValue(multiArray: attnMask),
                "conv_mask": MLFeatureValue(multiArray: convMask),
            ]))
        }

        // 3. Prepare batched 6-token prefill inputs & cross-KV buffers
        let decMode = bucket.decoderMode
        let maxEnc = bucket.maxEnc
        let state = decoderStates[decMode]!
        let crossMask = try Self.makeAdditiveMaskF16([1, 1, 1, maxEnc], valid: l3, maskVal: Float16(assets.meta.maskValue))

        let promptIds = try prompt(language: language, mode: mode)
        let hidden = assets.meta.hidden
        let promptEmbeds = try MLMultiArray(shape: [1, NSNumber(value: hidden), 1, 6], dataType: .float16)
        guard promptIds.count == 6 else { throw CohereAssets.LoadError.invalid("Expected six prompt tokens") }
        if mappedEmbeddings != nil {
            try gather(promptIds, into: promptEmbeds)
        } else {
            promptEmbeds.withUnsafeMutableBytes { dst, _ in
                let p = dst.bindMemory(to: Float16.self)
                for s in 0..<6 {
                    let base = promptIds[s] * hidden
                    for c in 0..<hidden { p[c * 6 + s] = embedFP16[base + c] }
                }
            }
        }

        var preDict: [String: MLFeatureValue] = [
            "inputs_embeds": MLFeatureValue(multiArray: promptEmbeds),
            "self_mask": MLFeatureValue(multiArray: prefillSelfMask),
            "cross_mask": MLFeatureValue(multiArray: crossMask),
        ]
        for layer in 0..<assets.meta.layers {
            guard let ck = encOut.featureValue(for: "cross_k_\(layer)")?.multiArrayValue,
                  let cv = encOut.featureValue(for: "cross_v_\(layer)")?.multiArrayValue else {
                throw TranscribeError.missingOutput("cross_k/v_\(layer)")
            }
            if tEnc < maxEnc {
                preDict["cross_k_\(layer)_in"] = MLFeatureValue(multiArray: try padCrossKV(ck, tEnc: tEnc, maxEnc: maxEnc))
                preDict["cross_v_\(layer)_in"] = MLFeatureValue(multiArray: try padCrossKV(cv, tEnc: tEnc, maxEnc: maxEnc))
            } else {
                preDict["cross_k_\(layer)_in"] = MLFeatureValue(multiArray: ck)
                preDict["cross_v_\(layer)_in"] = MLFeatureValue(multiArray: cv)
            }
        }

        // 4. Batched Prefill -> First token!
        let preOut = try measure("prefill") {
            try prefillModels[decMode]!.prediction(from: MLDictionaryFeatureProvider(dictionary: preDict), using: state)
        }
        guard let preLogits = preOut.featureValue(for: "logits")?.multiArrayValue else {
            throw TranscribeError.missingOutput("prefill logits")
        }
        var (nextTok, nextProb) = argmaxAndProb(preLogits)
        firstClock = stamp()
        var generated: [Int] = []
        var probs: [Float] = []

        // 5. Autoregressive Decode loop (100% pure-ANE stateful)
        let decModel = decodeModels[decMode]!
        let stepEmbed = try MLMultiArray(shape: [1, NSNumber(value: hidden), 1, 1], dataType: .float16)
        let tDec0 = CFAbsoluteTimeGetCurrent()
        var pos = 6
        let maxNew = 448
        let maxPos = min(maxDecLen - 1, 6 + maxNew - 1)

        while nextTok != assets.meta.eosTokenId && pos <= maxPos {
            generated.append(nextTok)
            probs.append(nextProb)
            if pos >= maxPos { break }

            if mappedEmbeddings != nil {
                try gather([nextTok], into: stepEmbed)
            } else {
                stepEmbed.withUnsafeMutableBytes { dst, _ in
                    let p = dst.bindMemory(to: Float16.self)
                    let base = nextTok * hidden
                    for c in 0..<hidden { p[c] = embedFP16[base + c] }
                }
            }
            let out = try decModel.prediction(
                from: MLDictionaryFeatureProvider(dictionary: [
                    "inputs_embeds": MLFeatureValue(multiArray: stepEmbed),
                    "cos": MLFeatureValue(multiArray: ropeCos[pos]),
                    "sin": MLFeatureValue(multiArray: ropeSin[pos]),
                    "write_mask": MLFeatureValue(multiArray: writeMasks[pos]),
                    "keep_mask": MLFeatureValue(multiArray: keepMasks[pos]),
                    "self_mask": MLFeatureValue(multiArray: stepSelfMasks[pos]),
                    "cross_mask": MLFeatureValue(multiArray: crossMask),
                ]),
                using: state
            )
            guard let logits = out.featureValue(for: "logits")?.multiArrayValue else {
                throw TranscribeError.missingOutput("decode logits")
            }
            (nextTok, nextProb) = argmaxAndProb(logits)
            pos += 1
        }
        timings["decoder"] = CFAbsoluteTimeGetCurrent() - tDec0
        timings["decoderSteps"] = Double(generated.count)

        let text = decoderTokenizer.decode(generated).trimmingCharacters(in: .whitespacesAndNewlines)

        // 6. Optional 10ms Word & Sentence Timestamps (CTC + Boundary heads)
        var alignedWords: [CohereWordTime] = []
        var alignErr: String? = nil
        if computeTimestamps,
           let bndHead = boundaryHeads[bucket.tag],
           let encL8 = encOut.featureValue(for: "enc_l8")?.multiArrayValue,
           let encL18 = encOut.featureValue(for: "enc_l18")?.multiArrayValue {
            let tAl0 = CFAbsoluteTimeGetCurrent()
            var fullHead: MLMultiArray?
            if sparseHead == nil {
                guard let head = ctcHeads[bucket.tag] else { throw TranscribeError.missingOutput("CTC model") }
                let out = try head.prediction(from: MLDictionaryFeatureProvider(dictionary: [
                    "enc_l8": MLFeatureValue(multiArray: encL8)
                ]))
                fullHead = out.featureValue(for: "ts_logits")?.multiArrayValue
            }

            // Prepare FP32 inputs for boundary head
            let melF32 = try MLMultiArray(shape: [1, 1, NSNumber(value: tMel), 128], dataType: .float32)
            melF32.withUnsafeMutableBytes { dst, _ in
                let p = dst.bindMemory(to: Float.self)
                p.initialize(repeating: 0)
                let copyCount = min(validMel, rawFeats.count / 128) * 128
                rawFeats.withUnsafeBufferPointer { src in
                    p.baseAddress!.update(from: src.baseAddress!, count: copyCount)
                }
            }
            let amF32 = try MLMultiArray(shape: [1, NSNumber(value: tMel)], dataType: .float32)
            amF32.withUnsafeMutableBytes { dst, _ in
                let p = dst.bindMemory(to: Float.self)
                for i in 0..<tMel { p[i] = i < validMel ? 1.0 : 0.0 }
            }
            let l18F32 = try Self.toFloat32Array(encL18)
            let bndOut = try bndHead.prediction(from: MLDictionaryFeatureProvider(dictionary: [
                "enc_l18": MLFeatureValue(multiArray: l18F32),
                "mel": MLFeatureValue(multiArray: melF32),
                "attention_mask": MLFeatureValue(multiArray: amF32),
            ]))
            let bndLogits = bndOut.featureValue(for: "boundary_logits")?.multiArrayValue.map { Self.toFloats($0) }

            let words = CohereWordSplitter.words(
                generated: generated,
                language: language,
                decoder: decoderTokenizer,
                ctc: ctcEncoder
            )
            let aligned: (words: [CohereWordTime], error: String?)
            if let projection = sparseHead {
                aligned = try aligner.alignSparse(words: words, hidden: encL8, projection: projection,
                                                 validMelFrames: validMel, boundaryLogits: bndLogits)
            } else if let logits = fullHead, let width = logits.shape.last?.intValue {
                aligned = aligner.align(words: words, tsLogits: Self.toFloats(logits), classes: width,
                                        validMelFrames: validMel, boundaryLogits: bndLogits)
            } else {
                throw TranscribeError.missingOutput("ts_logits")
            }
            alignedWords = aligned.words
            alignErr = aligned.error
            timings["align"] = CFAbsoluteTimeGetCurrent() - tAl0
        } else if computeTimestamps {
            throw TranscribeError.missingOutput("timing taps")
        }

        return Result(
            text: text,
            tokens: generated,
            tokenProbs: probs,
            words: alignedWords,
            alignmentError: alignErr,
            bucket: bucket.name,
            timings: timings
        )
    }

    // MARK: - Helpers

    private static func makeBinaryMaskF16(_ shape: [Int], valid: Int) throws -> MLMultiArray {
        let arr = try MLMultiArray(shape: shape.map { NSNumber(value: $0) }, dataType: .float16)
        let n = shape.reduce(1, *)
        arr.withUnsafeMutableBytes { raw, _ in
            let p = raw.bindMemory(to: Float16.self)
            for i in 0..<n { p[i] = i < valid ? 1 : 0 }
        }
        return arr
    }

    private static func makeAdditiveMaskF16(_ shape: [Int], valid: Int, maskVal: Float16) throws -> MLMultiArray {
        let arr = try MLMultiArray(shape: shape.map { NSNumber(value: $0) }, dataType: .float16)
        let n = shape.reduce(1, *)
        arr.withUnsafeMutableBytes { raw, _ in
            let p = raw.bindMemory(to: Float16.self)
            for i in 0..<n { p[i] = i < valid ? 0 : maskVal }
        }
        return arr
    }

    private func padCrossKV(_ src: MLMultiArray, tEnc: Int, maxEnc: Int) throws -> MLMultiArray {
        let dst = try MLMultiArray(shape: [1, 8, NSNumber(value: maxEnc), 128], dataType: .float16)
        let srcS1 = src.strides[1].intValue
        let srcS2 = src.strides[2].intValue
        let srcS3 = src.strides[3].intValue
        dst.withUnsafeMutableBytes { dRaw, _ in
            let dp = dRaw.bindMemory(to: Float16.self)
            dp.initialize(repeating: 0)
            src.withUnsafeBytes { sRaw in
                let sp = sRaw.bindMemory(to: Float16.self)
                for h in 0..<8 {
                    let dHead = h * maxEnc * 128
                    let sHead = h * srcS1
                    if options.bulk && srcS3 == 1 && srcS2 == 128 && sHead + tEnc * 128 <= sp.count {
                        dp.baseAddress!.advanced(by: dHead).update(from: sp.baseAddress!.advanced(by: sHead), count: tEnc * 128)
                        continue
                    }
                    for t in 0..<tEnc {
                        let dRow = dHead + t * 128
                        let sRow = sHead + t * srcS2
                        if srcS3 == 1 {
                            for d in 0..<128 { dp[dRow + d] = sp[sRow + d] }
                        } else {
                            for d in 0..<128 { dp[dRow + d] = sp[sRow + d * srcS3] }
                        }
                    }
                }
            }
        }
        return dst
    }

    private func argmaxAndProb(_ logits: MLMultiArray) -> (Int, Float) {
        let count = logits.count
        var bestIdx = 0
        var bestVal: Float = -.greatestFiniteMagnitude
        var vals = [Float](repeating: 0, count: count)
        if logits.dataType == .float16 {
            logits.withUnsafeBytes { raw in
                let p = raw.bindMemory(to: Float16.self)
                for i in 0..<count {
                    let v = Float(p[i])
                    vals[i] = v
                    if v > bestVal { bestVal = v; bestIdx = i }
                }
            }
        } else {
            logits.withUnsafeBytes { raw in
                let p = raw.bindMemory(to: Float.self)
                for i in 0..<count {
                    let v = p[i]
                    vals[i] = v
                    if v > bestVal { bestVal = v; bestIdx = i }
                }
            }
        }
        if options.vector {
            vDSP.add(-bestVal, vals, result: &vals)
            var n = Int32(count)
            vals.withUnsafeMutableBufferPointer { w in vvexpf(w.baseAddress!, w.baseAddress!, &n) }
            return (bestIdx, 1.0 / max(vDSP.sum(vals), 1e-12))
        }
        var sumExp: Float = 0
        for v in vals { sumExp += expf(v - bestVal) }
        return (bestIdx, 1.0 / max(sumExp, 1e-12))
    }

    private static func toFloats(_ a: MLMultiArray) -> [Float] {
        let shape = a.shape.map { $0.intValue }
        let strides = a.strides.map { $0.intValue }
        let count = shape.reduce(1, *)
        var out = [Float](repeating: 0, count: count)
        guard count > 0 else { return out }
        var dense = true
        var expected = 1
        for d in stride(from: shape.count - 1, through: 0, by: -1) {
            if shape[d] > 1 && strides[d] != expected { dense = false }
            expected *= shape[d]
        }
        a.withUnsafeBytes { raw in
            if dense {
                if a.dataType == .float32 {
                    let p = raw.bindMemory(to: Float.self)
                    out.withUnsafeMutableBufferPointer { dst in dst.baseAddress!.update(from: p.baseAddress!, count: count) }
                } else {
                    let p = raw.bindMemory(to: Float16.self)
                    for i in 0..<count { out[i] = Float(p[i]) }
                }
            } else if a.dataType == .float16, shape.count == 3, shape[0] == 1,
                      shape[2] == 14_965, strides[2] == 1, strides[1] > shape[2] {
                // CTC logits may have padding between otherwise contiguous rows.
                let src = raw.bindMemory(to: Float16.self)
                let width = shape[2], pitch = strides[1]
                for row in 0..<shape[1] {
                    let from = row * pitch, to = row * width
                    for col in 0..<width {
                        out[to + col] = Float(src[from + col])
                    }
                }
            } else {
                let rank = shape.count
                var idx = [Int](repeating: 0, count: rank)
                for i in 0..<count {
                    var off = 0
                    for d in 0..<rank { off += idx[d] * strides[d] }
                    out[i] = a.dataType == .float32
                        ? raw.bindMemory(to: Float.self)[off]
                        : Float(raw.bindMemory(to: Float16.self)[off])
                    for d in stride(from: rank - 1, through: 0, by: -1) {
                        idx[d] += 1
                        if idx[d] < shape[d] { break }
                        idx[d] = 0
                    }
                }
            }
        }
        return out
    }

    private static func toFloat32Array(_ a: MLMultiArray) throws -> MLMultiArray {
        let floats = toFloats(a)
        let out = try MLMultiArray(shape: a.shape, dataType: .float32)
        out.withUnsafeMutableBytes { dst, _ in
            floats.withUnsafeBufferPointer { src in
                dst.baseAddress!.copyMemory(from: src.baseAddress!, byteCount: floats.count * MemoryLayout<Float>.size)
            }
        }
        return out
    }
}
