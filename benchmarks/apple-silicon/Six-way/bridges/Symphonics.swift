// Comparison bridge. Build with the pinned SYMPHONICS Swift code.
import CoreML
import Foundation
func labLoadModel(contentsOf url:URL,configuration:MLModelConfiguration)throws -> MLModel {
    try Task.checkCancellation()
    return try MLModel(contentsOf:url,configuration:configuration)
}
func symCheck()throws { try Task.checkCancellation() }
public enum SymphonicsRunner {
    public static func open(_ url:URL)throws -> ([Float],String)throws -> (String,[(String,Double,Double)],Bool) {
        let engine=try CohereEngine(directory:url,computeUnits:.cpuAndNeuralEngine)
        let tr=engine.transcriber
        guard try ["en","zh","ja","vi"].allSatisfy({try tr.prompt(language:$0,mode:.verbatim).count==6}) else {throw CocoaError(.fileReadCorruptFile)}
        return { samples,lang in
            let r=try tr.transcribe(samples:samples,language:lang,mode:.verbatim,useBoundaryHead:true)
            return (r.text,r.words.map{($0.text,Double($0.start),Double($0.end))},
                    r.alignmentError != nil || r.tokens.count+6>=tr.assets.meta.maxLen)
        }
    }
}
