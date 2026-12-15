import Foundation

// アプリ側のビルド設定が「既定のアクター分離 = MainActor」(Xcode 26 の新規アプリの既定)の場合、型に何も付けないと
// すべてメインスレッドで動いてしまう(Core ML の推論中に画面が固まる)。nonisolated で既定の分離から外す。
/// モデルフォルダに同梱の資産(トークナイザ・正規化表・メルフィルタ・整列パラメータ・デコーダ情報)をまとめて読む。
///
/// - assetsDirectory: <モデルフォルダ>/assets(トークナイザ・正規化表・メルフィルタ・整列パラメータ)
/// - modelDirectory : <モデルフォルダ>(mlpackage / mlmodelc・decoder_meta.json・embed_tokens.f16.bin)
nonisolated public struct CohereAssets {
    // CTC(単語タイミング)用トークナイザ
    public let ctcVocab: [String?]
    public let ctcMerges: [(String, String)]
    public let ctcNormalizerSteps: [[String: Any]]
    public let ctcBlankId: Int

    // デコーダ用トークナイザ
    public let decoderVocab: [String?]
    public let decoderSpecialIds: Set<Int>
    public let languageTokens: [String: Int]

    // 文字の正規化表
    public let casefoldTable: [Unicode.Scalar: String]
    public let nfkcExceptions: [Unicode.Scalar: String]

    // 特徴量・整列
    public let melFilters: [Float]   // [nMel * nBins] 行優先(mel, bin)
    public let nMel: Int
    public let nBins: Int
    public let subsamplingFactor: Int
    public let boundaryWindowFrames: Int
    public let boundaryPenalty: Double
    public let boundaryMinDurationFrames: Int
    public let hopSeconds: Double

    // デコーダの形
    public let meta: DecoderMeta

    public struct DecoderMeta {
        public let layers: Int
        public let heads: Int
        public let kvHeads: Int
        public let headDim: Int
        public let hidden: Int
        public let vocab: Int
        public let maxLen: Int
        public let encoderFrames: Int
        public let melFrames: Int
        public let eosTokenId: Int
        public let decoderStartTokenId: Int
        public let maskValue: Float
    }

    public enum LoadError: Error, CustomStringConvertible {
        case missing(String)
        case invalid(String)
        public var description: String {
            switch self {
            case .missing(let s): return "資産が見つかりません: \(s)"
            case .invalid(let s): return "資産の形式が想定と違います: \(s)"
            }
        }
    }

    public init(assetsDirectory: URL, modelDirectory: URL) throws {
        func json(_ url: URL) throws -> Any {
            guard FileManager.default.fileExists(atPath: url.path) else { throw LoadError.missing(url.path) }
            return try JSONSerialization.jsonObject(with: Data(contentsOf: url))
        }
        func dict(_ any: Any, _ name: String) throws -> [String: Any] {
            guard let d = any as? [String: Any] else { throw LoadError.invalid(name) }
            return d
        }
        func int(_ d: [String: Any], _ key: String) throws -> Int {
            if let v = d[key] as? Int { return v }
            if let v = d[key] as? Double { return Int(v) }
            throw LoadError.invalid(key)
        }

        // --- CTC トークナイザ ---
        let ctc = try dict(json(assetsDirectory.appendingPathComponent("ctc_tokenizer.json")), "ctc_tokenizer.json")
        ctcVocab = (ctc["vocab"] as? [Any])?.map { $0 as? String } ?? []
        ctcMerges = (ctc["merges"] as? [[String]])?.compactMap { $0.count == 2 ? ($0[0], $0[1]) : nil } ?? []
        let normalizer = try dict(ctc["normalizer"] as Any, "normalizer")
        ctcNormalizerSteps = (normalizer["normalizers"] as? [[String: Any]]) ?? [normalizer]
        ctcBlankId = try int(ctc, "blank_id")
        if ctcVocab.isEmpty || ctcMerges.isEmpty { throw LoadError.invalid("ctc_tokenizer.json の vocab / merges") }

        // --- デコーダ用トークナイザ ---
        let dec = try dict(json(assetsDirectory.appendingPathComponent("decoder_tokenizer.json")), "decoder_tokenizer.json")
        decoderVocab = (dec["vocab"] as? [Any])?.map { $0 as? String } ?? []
        var special = Set<Int>()
        for t in (dec["added_tokens"] as? [[String: Any]]) ?? [] {
            if (t["special"] as? Bool) == true, let id = t["id"] as? Int { special.insert(id) }
        }
        decoderSpecialIds = special
        languageTokens = (dec["language_tokens"] as? [String: Int]) ?? [:]

        // --- casefold 表と NFKC 例外表 ---
        // [String: String] に変換すると、Swift の String は正準等価で比較されるため
        // "K"(U+004B)と "K"(ケルビン記号 U+212A)のようなキーが1つに潰れてしまう。
        // NSDictionary のまま(UTF-16 の完全一致で)走査してスカラーをキーにする
        func scalarMap(_ any: Any?) -> [Unicode.Scalar: String] {
            var out: [Unicode.Scalar: String] = [:]
            guard let d = any as? NSDictionary else { return out }
            d.forEach { key, value in
                guard let k = key as? NSString, let v = value as? NSString else { return }
                let scalars = Array((k as String).unicodeScalars)
                if scalars.count == 1 { out[scalars[0]] = v as String }
            }
            return out
        }
        casefoldTable = try scalarMap(json(assetsDirectory.appendingPathComponent("casefold_table.json")))
        let exc = try dict(json(assetsDirectory.appendingPathComponent("ctc_normalizer_exceptions.json")), "exceptions")
        nfkcExceptions = scalarMap(exc["after_nfkc_replace"])

        // --- 整列パラメータとメルフィルタ ---
        let p = try dict(json(assetsDirectory.appendingPathComponent("aligner_params.json")), "aligner_params.json")
        subsamplingFactor = try int(p, "subsampling_factor")
        boundaryWindowFrames = try int(p, "word_boundary_window_frames")
        boundaryPenalty = (p["word_boundary_penalty"] as? Double) ?? 0.05
        boundaryMinDurationFrames = try int(p, "word_boundary_min_duration_frames")
        let hop = (p["fe_hop_length"] as? Int) ?? 160
        let sr = (p["fe_sampling_rate"] as? Int) ?? 16000
        hopSeconds = Double(hop) / Double(sr)
        let shape = (p["mel_filters_shape"] as? [Int]) ?? [128, 257]
        nMel = shape[0]
        nBins = shape[1]
        let melURL = assetsDirectory.appendingPathComponent("mel_filters.f32.bin")
        guard FileManager.default.fileExists(atPath: melURL.path) else { throw LoadError.missing(melURL.path) }
        let melData = try Data(contentsOf: melURL)
        melFilters = melData.withUnsafeBytes { Array($0.bindMemory(to: Float.self)) }
        if melFilters.count != nMel * nBins { throw LoadError.invalid("mel_filters.f32.bin の要素数") }

        // --- デコーダのメタ情報 ---
        let m = try dict(json(modelDirectory.appendingPathComponent("decoder_meta.json")), "decoder_meta.json")
        meta = try DecoderMeta(
            layers: int(m, "layers"), heads: int(m, "heads"), kvHeads: int(m, "kv_heads"),
            headDim: int(m, "head_dim"), hidden: int(m, "hidden"), vocab: int(m, "vocab"),
            maxLen: int(m, "max_len"), encoderFrames: int(m, "encoder_frames"),
            melFrames: int(m, "mel_frames"), eosTokenId: int(m, "eos_token_id"),
            decoderStartTokenId: int(m, "decoder_start_token_id"),
            maskValue: Float((m["mask_value"] as? Double) ?? -1e4))
    }
}
