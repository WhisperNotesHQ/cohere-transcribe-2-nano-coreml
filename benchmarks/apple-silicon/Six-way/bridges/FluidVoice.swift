// Comparison bridge. Build as a separate module with the pinned FluidVoice adapter.
import CoreML
import Foundation
func labLoadModel(contentsOf url:URL, configuration:MLModelConfiguration)throws -> MLModel {
    try Task.checkCancellation()
    return try MLModel(contentsOf:url,configuration:configuration)
}
public enum VoiceRunner {
    public static func open(_ url:URL)throws -> ([Float],String)throws -> (String,[(String,Double,Double)],Bool) {
        let model=try NFVPipeline(modelDir:url,encoderUnits:.cpuAndNeuralEngine,
             decoderUnits:.cpuAndNeuralEngine,loadTimingHeads:true,loadProgress:{ _ in })
        guard model.cfg.model_id=="nano",model.cfg.sample_rate==16000 else {throw CocoaError(.fileReadCorruptFile)}
        return { samples,lang in
            let r=try model.transcribeWindow(samples,offsetSec:0,language:lang,mode:"verbatim",
                                             timestamps:true,loopRecovery:true)
            return (r.text,r.words.map{($0.word,Double($0.start),Double($0.end))},
                       r.cappedWindows>0 || r.unreadableWindows>0 || r.truncatedLoopWindows>0)
        }
    }
}
