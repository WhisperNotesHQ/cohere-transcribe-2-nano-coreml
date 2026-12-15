// Copyright 2026 Whisper Notes · Apache-2.0
import CoreML
import Foundation

let multiModes=["pack8","packDev","packLong","packShort","packPilot","packCheck","packReverse","packMore","packMixed","packEdge","packCert"] + (0..<8).map{"packSet"+String($0)}
let prefixModes=["live1s","live2s","live1sDev","live2sDev","live1sCheck","live2sCheck"] + (0..<8).flatMap{["live1s"+String($0),"live2s"+String($0)]}
private func readCases(_ parent:URL,_ name:String)throws->[MeasuringWindow]{
    let rows=try JSONDecoder().decode([BenchClip].self,from:Data(contentsOf:parent.appendingPathComponent(name+".json")))
    try require(!rows.isEmpty,"empty list")
    return rows.map{MeasuringWindow(item:$0,dir:parent)}
}
func frontier(_ root:URL,_ tag:String,_ suite:String,_ thermal:Int,_ log:([String:Any])throws->Void)throws{
    let data=root.appendingPathComponent("data")
    let path=root.appendingPathComponent("compare/twin/search/inputs")
    let base=try readCases(data,"items")
    try require(base.count==8,"missing warm audio")
    try check(thermal)
    try log(["phase":"begin","mode":suite+tag,"tag":tag,"suite":suite,"status":try status()])
    if prefixModes.contains(suite){
        return try preview(root,path,tag,suite,thermal,base,log)
    }
    let items:[MeasuringWindow]
    switch suite {
    case "pack8":items=base
    case "packLong":items=try readCases(path,"long")
    case "packDev":items=try readCases(path,"stressPilot")
    case "packPilot":items=try readCases(path,"pilot")
    case "packShort":items=try readCases(path,"short")
    case "packCheck":items=try readCases(path,"check")
    case "packMore":items=try readCases(path,"confirm")
    case "packMixed":items=try readCases(path,"mixed")
    case "packReverse":items=Array(try readCases(path,"stressPilot").reversed())
    case "packEdge":items=try readCases(path,"edge")
    case "packCert":items=try readCases(path,"cert")
    default:
        try require(suite.hasPrefix("packSet"),"unknown suite")
        items=try readCases(path,"confirm"+suite.suffix(1))
    }
    let flagsPath=path.appendingPathComponent("options.json")
    let flags=FileManager.default.fileExists(atPath:flagsPath.path) ? try JSONDecoder().decode([String:Int].self,from:Data(contentsOf:flagsPath)) : [:]
    let overlap=flags[tag] ?? 0
    let serial:Infer?,service:WindowSchedule?
    let start=stamp()
    if tag.first?.isNumber==true {
        let definitions=try JSONDecoder().decode([String:[Int]].self,from:Data(contentsOf:path.appendingPathComponent("planes.json")))
        let names=try JSONDecoder().decode([String:String].self,from:Data(contentsOf:path.appendingPathComponent("roster.json")))
        guard let name=names[tag],let v=definitions[name],v.count>=4 else{throw Failure("shape")}
        let shape=try LaneShape(v[0],v[1],v[2],v[3]>0,fast:v.count<5 || v[4]>0)
        service=try WindowSchedule(path:path,root:root,method:name,shape:shape)
        serial=nil
    }else{
        serial=try create(tag,root:root);service=nil
    }
    let load=stamp()-start
    try log(["phase":"load","seconds":load,"status":try status()])
    func run(_ batch:[MeasuringWindow],_ phase:String)throws {
        try check(thermal)
        let t=stamp(),c=clock()
        var stat=BatchProfile()
        var result=[LabOutput]()
        if let serial {
            for item in batch {
                try check(thermal)
                try autoreleasepool {
                    let ts=stamp()
                    let pcm=try item.read()
                    stat.fetch+=stamp()-ts
                    let x=try serial(pcm,item.item.lang,true)
                    stat.alignment+=x.stages["align"] ?? 0
                    result.append(LabOutput(clip:item.item,x:x,ready:stamp()))
                }
            }
        } else if let service {
            if overlap==0 { result=try service.test(batch,thermal,&stat) }
            else {result=try service.overlap(batch,thermal,overlap,&stat)}
        } else {throw Failure("missing driver")}
        let elapsed=stamp()-t
        let cpu=Double(clock()-c)/Double(CLOCKS_PER_SEC)
        let snapshot=try status()
        try check(thermal)
        let byID=result.sorted{$0.clip.id<$1.clip.id}
        try require(batch.map{$0.item.id}.sorted()==byID.map{$0.clip.id} && Set(byID.map{$0.clip.id}).count==batch.count,"wrong set")
        try log(["phase":phase,"seconds":elapsed,"cpu":cpu,"n":batch.count,"width":service?.spec.lanes ?? 1,
                 "status":snapshot,"overlap":overlap,"calls":stat.count,"fallbacks":stat.replays,"fetch":stat.fetch,
                 "encoder":stat.encoder,"decode":stat.decode,"alignment":stat.alignment,
                 "items":try byID.map{try $0.summary("result",t)}])
    }
    try autoreleasepool{try run(base,"first8")}
    try autoreleasepool{try run(items,"batch")}
    try check(thermal)
    try log(["phase":"complete","status":try status()])
}
private func preview(_ root:URL,_ path:URL,_ tag:String,_ suite:String,_ thermal:Int,_ base:[MeasuringWindow],_ log:([String:Any])throws->Void)throws{
    let step=suite.hasPrefix("live1s") ? 1:2
    let limit=step==1 ? 6:14
    let name=suite.hasSuffix("Dev") ? "stressPilot":(suite.hasSuffix("Check") ? "check":(suite.last?.isNumber==true ? "confirm"+suite.suffix(1):"live"))
    let items=try readCases(path,name)
    let model=root.appendingPathComponent("data/model")
    func url(_ name:String)->URL {model.appendingPathComponent(name+".mlmodelc")}
    try require(["A","6","7","8","9","q","p","j"].contains(tag),"preview policy")
    let start=stamp()
    let single=(tag=="p" || tag=="j") ? try Forward(tag,root:root):nil
    let v=try single?.v ?? Vocabulary(directory:model),fe=try single?.fe ?? Frontend(directory:model)
    let r=try single?.r ?? Recognizer(directory:model,encoderURL:url("CohereEncoder"),projectionURL:url("NanoCrossKV"),decoderURL:url("NanoDecoderStep"),boundaryURL:url("NanoBoundary"))
    let threshold:Float=tag=="7" ? 0:(tag=="8" ? 0.125:0.0625)
    let guardBlock=(tag=="A" || single != nil) ? nil:try SafeReplay(path:path,root:model,width:4,threshold:threshold,fastTail:tag=="q")
    let load=stamp()-start
    try log(["phase":"load","seconds":load,"status":try status()])
    func visit(_ entry:MeasuringWindow,_ phase:String)throws {
        let all=try entry.read()
        let n=min(all.count,limit*16000)
        var cuts=Array(stride(from:step*16000,through:n,by:step*16000))
        if n-(cuts.last ?? 0)>=8000 {cuts.append(n)}
        let prompt=try v.prompt(entry.item.lang)
        var prior=[Int]()
        for count in cuts {
            try check(thermal)
            try autoreleasepool {
                let pcm=Array(all.prefix(count))
                let t=stamp(),c=clock()
                let w=try Window(samples:count)
                let m=try fe.features(pcm,window:w)
                let ids:[Int],accepted:Int,truncated:Bool,reset:Bool
                let tryBlock=guardBlock != nil && prior.count >= (tag=="9" ? 8:4)
                if let single {
                    var stages=[String:Double]()
                    let (z,_)=try single.decode(m,w,prompt,single.select(w.slots),&stages)
                    ids=z.ids;accepted=0;truncated=z.truncated;reset=false
                }else if tryBlock,let guardBlock {
                    (ids,accepted,truncated,_,reset)=try guardBlock.replay(r,m,w,prompt,prior)
                }else {
                    let (z,_)=try r.decode(m,window:w,prompt:prompt)
                    ids=z.ids;accepted=0;truncated=z.truncated;reset=false
                }
                let text=try v.transcript(ids).text
                let elapsed=stamp()-t
                let cpu=Double(clock()-c)/Double(CLOCKS_PER_SEC)
                try check(thermal)
                try log(["phase":phase,"seconds":elapsed,"cpu":cpu,"status":try status(),
                         "id":entry.item.id,"count":ids.count,"idsSha":ids.withUnsafeBytes{hash(Data($0))},
                         "textSha":hash(Data(text.utf8)),"truncated":truncated,"frames":count,
                         "prior":prior.count,"accepted":accepted,"width":tryBlock ? 4:0,"fallback":reset])
                prior=truncated ? []:ids
            }
        }
    }
    for item in base.prefix(2) {try visit(item,"warm")}
    for item in items{try visit(item,"update")}
    try check(thermal)
    try log(["phase":"complete","status":try status()])
}
