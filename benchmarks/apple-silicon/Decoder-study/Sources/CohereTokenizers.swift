import Foundation

// アプリ側のビルド設定が「既定のアクター分離 = MainActor」(Xcode 26 の新規アプリの既定)の場合、型に何も付けないと
// すべてメインスレッドで動いてしまう(Core ML の推論中に画面が固まる)。nonisolated で既定の分離から外す。
/// Unicode スカラー列をそのままキーにする(Swift の String は正準等価で比較されるため、
/// 合成済みと分解済みの文字が同じキー扱いになってしまう。トークナイザでは区別が必要)
nonisolated struct ScalarKey: Hashable {
    let v: [UInt32]
    init<S: Sequence>(_ scalars: S) where S.Element == Unicode.Scalar { v = scalars.map { $0.value } }
    init(_ s: String) { self.init(s.unicodeScalars) }
}

nonisolated struct ScalarPair: Hashable {
    let a: ScalarKey
    let b: ScalarKey
}

// MARK: - デコーダ用(トークン ID → 文字列)

/// tokenizers の decoder(Replace ▁→空白 / ByteFallback / Fuse / 先頭の空白1文字を除去)と同じ処理
nonisolated public final class CohereDecoderTokenizer {
    public let vocab: [String]
    public let specialIds: Set<Int>
    public let languageTokens: [String: Int]
    private let idByToken: [String: Int]

    public init(assets: CohereAssets) {
        vocab = assets.decoderVocab.map { $0 ?? "" }
        specialIds = assets.decoderSpecialIds
        languageTokens = assets.languageTokens
        var m: [String: Int] = [:]
        for (i, t) in vocab.enumerated() where m[t] == nil { m[t] = i }
        idByToken = m
    }

    public func id(of token: String) -> Int? { idByToken[token] }

    /// processor.decode(ids, skip_special_tokens=) の .strip() 前と同じ結果
    public func decode(_ ids: [Int], skipSpecial: Bool = true) -> String {
        var text = ""
        var bytes: [UInt8] = []
        func flush() {
            guard !bytes.isEmpty else { return }
            if let s = String(bytes: bytes, encoding: .utf8) {
                text += s
            } else {
                text += String(repeating: "\u{FFFD}", count: bytes.count)
            }
            bytes.removeAll()
        }
        for id in ids {
            if skipSpecial && specialIds.contains(id) { continue }
            guard id >= 0, id < vocab.count else { continue }
            let piece = vocab[id]
            if let b = Self.byteValue(piece) {
                bytes.append(b)
                continue
            }
            flush()
            text += piece.replacingOccurrences(of: "\u{2581}", with: " ")
        }
        flush()
        if text.hasPrefix(" ") { text.removeFirst() }
        return text
    }

    /// convert_tokens_to_string([piece]) と同じ(1トークンだけを文字列にする)
    public func pieceText(_ id: Int) -> String { decode([id], skipSpecial: false) }

    /// "<0xE3>" のようなバイトトークンなら、その値
    static func byteValue(_ piece: String) -> UInt8? {
        guard piece.utf8.count == 6, piece.hasPrefix("<0x"), piece.hasSuffix(">") else { return nil }
        let hex = piece.dropFirst(3).dropLast()
        return UInt8(hex, radix: 16)
    }
}

// MARK: - CTC 用(単語 → CTC ラベル)

/// alignment_tokenizer.encode(NFKC(word).casefold()) と同じ処理
///
/// 正規化の各段(資産の normalizer を順に適用):
///   Replace(正規表現)… NSRegularExpression(ICU)でそのまま実行
///   Strip            … 前後の空白を除去
///   Precompiled      … NFKC で代用し、合成し直されたギリシャ文字だけ例外表で分解形に戻す
///   Prepend          … 空でなければ先頭に "▁"
///   Replace(文字列)  … " " → "▁"
/// その後、Unicode スカラー単位の BPE(merge 表の順位が小さいペアから結合)。
/// 語彙にない記号は UTF-8 のバイトトークン(<0xXX>)に分解する(byte_fallback)。
nonisolated public final class CohereCTCEncoder {
    private enum Step {
        case regex(NSRegularExpression, String)
        case literal(String, String)
        case strip
        case precompiled
        case prepend(String)
    }

    public let blankId: Int
    private let unkId: Int
    private let vocab: [ScalarKey: Int]
    private let ranks: [ScalarPair: Int]
    private let steps: [Step]
    private let casefold: [Unicode.Scalar: String]
    private let exceptions: [Unicode.Scalar: String]

    public init(assets: CohereAssets) throws {
        blankId = assets.ctcBlankId
        var v: [ScalarKey: Int] = [:]
        for (i, t) in assets.ctcVocab.enumerated() {
            if let t, v[ScalarKey(t)] == nil { v[ScalarKey(t)] = i }
        }
        vocab = v
        unkId = v[ScalarKey("<unk>")] ?? 0
        var r: [ScalarPair: Int] = [:]
        for (i, m) in assets.ctcMerges.enumerated() {
            let key = ScalarPair(a: ScalarKey(m.0), b: ScalarKey(m.1))
            if r[key] == nil { r[key] = i }
        }
        ranks = r
        casefold = assets.casefoldTable
        exceptions = assets.nfkcExceptions

        var s: [Step] = []
        for step in assets.ctcNormalizerSteps {
            let type = (step["type"] as? String) ?? ""
            switch type {
            case "Replace":
                let content = (step["content"] as? String) ?? ""
                let pattern = step["pattern"] as? [String: Any] ?? [:]
                if let re = pattern["Regex"] as? String {
                    s.append(.regex(try NSRegularExpression(pattern: re, options: []),
                                    NSRegularExpression.escapedTemplate(for: content)))
                } else if let lit = pattern["String"] as? String {
                    s.append(.literal(lit, content))
                }
            case "Strip": s.append(.strip)
            case "Precompiled", "NFKC": s.append(.precompiled)
            case "Prepend": s.append(.prepend((step["prepend"] as? String) ?? "\u{2581}"))
            default:
                throw CohereAssets.LoadError.invalid("未対応の正規化: \(type)")
            }
        }
        steps = s
    }

    /// unicodedata.normalize("NFKC", s).casefold()
    public func nfkcCasefold(_ s: String) -> String {
        var out = String.UnicodeScalarView()
        for u in s.precomposedStringWithCompatibilityMapping.unicodeScalars {
            if let f = casefold[u] { out.append(contentsOf: f.unicodeScalars) } else { out.append(u) }
        }
        return String(out)
    }

    /// alignment_tokenizer の normalizer(入力は NFKC + casefold 済み)
    public func normalize(_ input: String) -> String {
        var x = input
        for step in steps {
            switch step {
            case .regex(let re, let template):
                let ns = x as NSString
                x = re.stringByReplacingMatches(in: x, options: [], range: NSRange(location: 0, length: ns.length),
                                                withTemplate: template)
            case .literal(let a, let b):
                x = x.replacingOccurrences(of: a, with: b, options: .literal)
            case .strip:
                x = x.trimmingCharacters(in: .whitespacesAndNewlines)
            case .precompiled:
                var out = String.UnicodeScalarView()
                for u in x.precomposedStringWithCompatibilityMapping.unicodeScalars {
                    if let e = exceptions[u] { out.append(contentsOf: e.unicodeScalars) } else { out.append(u) }
                }
                x = String(out)
            case .prepend(let p):
                if !x.isEmpty { x = p + x }
            }
        }
        return x
    }

    /// 正規化済み文字列の BPE
    func bpe(_ normalized: String) -> [Int] {
        var syms: [[Unicode.Scalar]] = normalized.unicodeScalars.map { [$0] }
        while syms.count > 1 {
            var bestRank = Int.max, bestIndex = -1
            for i in 0..<(syms.count - 1) {
                if let r = ranks[ScalarPair(a: ScalarKey(syms[i]), b: ScalarKey(syms[i + 1]))], r < bestRank {
                    bestRank = r
                    bestIndex = i
                }
            }
            if bestIndex < 0 { break }
            syms[bestIndex] += syms[bestIndex + 1]
            syms.remove(at: bestIndex + 1)
        }
        var ids: [Int] = []
        for sym in syms {
            if let id = vocab[ScalarKey(sym)] {
                ids.append(id)
                continue
            }
            // byte_fallback: 1つでもバイトトークンが無ければ <unk>
            let utf8 = Array(String(String.UnicodeScalarView(sym)).utf8)
            let byteIds = utf8.map { vocab[ScalarKey(String(format: "<0x%02X>", $0))] }
            if byteIds.contains(where: { $0 == nil }) {
                ids.append(unkId)
            } else {
                ids.append(contentsOf: byteIds.compactMap { $0 })
            }
        }
        return ids
    }

    /// alignment_tokenizer.encode(NFKC(word).casefold())
    public func encode(_ word: String) -> [Int] { bpe(normalize(nfkcCasefold(word))) }

    /// 単語の CTC ラベル(blank を除く)
    public func labels(for word: String) -> [Int] { encode(word).filter { $0 != blankId } }
}

// MARK: - 単語への分割

nonisolated public enum CohereWordSplitter {
    static let noSpaceLanguages: Set<String> = ["ja", "zh"]

    /// 時刻を付ける単語と、その CTC ラベル。
    /// - 日本語・中国語: 生成されたトークン 1 つ = 1 単語(元実装は文字列を再トークナイズするが、同じ結果になる)
    /// - それ以外: 文字列を NFKC して空白で区切る(元実装の Metaspace 分割と同じ)
    public static func words(generated: [Int], language: String?,
                             decoder: CohereDecoderTokenizer, ctc: CohereCTCEncoder) -> [(text: String, labels: [Int])] {
        let tokens = generated.filter { !decoder.specialIds.contains($0) }
        let text = decoder.decode(tokens).trimmingCharacters(in: .whitespacesAndNewlines)
        let noSpace = language.map { noSpaceLanguages.contains($0) } ?? isChineseOrJapaneseScript(text)
        if noSpace {
            return noSpaceWords(tokens: tokens, decoder: decoder, ctc: ctc).map { (text: $0.text, labels: $0.labels) }
        }
        let normalized = text.precomposedStringWithCompatibilityMapping
        guard !normalized.isEmpty else { return [] }
        let metaspaced = "\u{2581}" + normalized.replacingOccurrences(of: " ", with: "\u{2581}", options: .literal)
        let parts = metaspaced.components(separatedBy: "\u{2581}").dropFirst()
        return parts.map { w in (text: w, labels: ctc.labels(for: w)) }
    }

    /// 日本語・中国語の単語(= トークン)。ただし語彙に無い文字はバイトトークン(<0xE9><0x88><0xB4> など)に
    /// 分かれて出てくるので、1 文字として読めるところまでまとめて 1 単語にする
    /// (1 トークンずつ文字列にすると "\u{FFFD}" になり、文字が化けて時刻も付かない)。
    /// - Parameter tokens: 特殊トークンを除いた生成トークン
    /// - Returns: 単語・CTC ラベル・元のトークン位置の範囲
    public static func noSpaceWords(tokens: [Int], decoder: CohereDecoderTokenizer,
                                    ctc: CohereCTCEncoder) -> [(text: String, labels: [Int], tokenRange: Range<Int>)] {
        var out: [(text: String, labels: [Int], tokenRange: Range<Int>)] = []
        var byteStart: Int? = nil
        var bytes: [UInt8] = []
        func flushBytes(upTo end: Int, force: Bool) {
            guard let start = byteStart else { return }
            if let s = String(bytes: bytes, encoding: .utf8) {
                out.append((s, ctc.labels(for: s), start..<end))
            } else if force {
                // 最後まで UTF-8 として読めなかった場合は元実装と同じく置換文字にする
                let s = decoder.decode(Array(tokens[start..<end]), skipSpecial: false)
                out.append((s, ctc.labels(for: s), start..<end))
            } else {
                return
            }
            byteStart = nil
            bytes.removeAll()
        }
        for (i, id) in tokens.enumerated() {
            let piece = id >= 0 && id < decoder.vocab.count ? decoder.vocab[id] : ""
            if let b = CohereDecoderTokenizer.byteValue(piece) {
                if byteStart == nil { byteStart = i }
                bytes.append(b)
                flushBytes(upTo: i + 1, force: false)   // 1 文字分そろったら区切る
                continue
            }
            flushBytes(upTo: i, force: true)
            let w = decoder.pieceText(id)
            out.append((w, ctc.labels(for: w), i..<(i + 1)))
        }
        flushBytes(upTo: tokens.count, force: true)
        return out
    }

    /// 文字の過半が漢字・かなか(言語を指定しない場合の元実装の推定)
    public static func isChineseOrJapaneseScript(_ text: String) -> Bool {
        var letters = 0, cjk = 0
        for u in text.unicodeScalars {
            switch u.properties.generalCategory {
            case .uppercaseLetter, .lowercaseLetter, .titlecaseLetter, .modifierLetter, .otherLetter:
                letters += 1
                if isChineseOrJapaneseChar(u.value) { cjk += 1 }
            default: break
            }
        }
        return 2 * cjk > letters
    }

    static func isChineseOrJapaneseChar(_ c: UInt32) -> Bool {
        (0x4E00...0x9FFF).contains(c) || (0x3400...0x4DBF).contains(c) || (0x20000...0x2A6DF).contains(c)
            || (0x2A700...0x2B73F).contains(c) || (0x2B740...0x2B81F).contains(c) || (0x2B820...0x2CEAF).contains(c)
            || (0xF900...0xFAFF).contains(c) || (0x2F800...0x2FA1F).contains(c) || (0x3040...0x30FF).contains(c)
            || (0x31F0...0x31FF).contains(c) || (0xFF66...0xFF9F).contains(c)
    }
}
