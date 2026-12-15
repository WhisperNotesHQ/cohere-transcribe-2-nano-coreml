"""Adapt the six-way driver to 28 reference recordings per process, keeping the recognition calls unchanged."""
from pathlib import Path
import sys

def expand(panel):
    def once(source,old,new):
        if source.count(old)!=1:raise ValueError(old)
        return source.replace(old,new)
    prepared=once(panel,'suite=="bench"','(0..<8).map({ "corpus"+String($0) }).contains(suite)')
    prepared=once(prepared,'let folder=root.appendingPathComponent("data")','let folder=root.appendingPathComponent("compare/twin/search/inputs")')
    prepared=once(prepared,'"items.json"','"confirm"+String(suite.suffix(1))+".json"')
    prepared=once(prepared,'base.count==8 && items.map{$0.lang}==["en","zh","ja","vi","en","zh","ja","vi"]','base.count==28 && Set(items.map{$0.lang}).count==14')
    prepared=once(prepared,'for phase in ["warm","measured"]','for phase in ["reference_test"]')
    prepared=once(prepared,'"text":hash(Data(text.utf8))','"transcript_local":text,"text":hash(Data(text.utf8))')
    return prepared

if __name__=='__main__':
    source,dest=map(Path,sys.argv[1:])
    result=expand(source.read_text())
    with dest.open('x')as f:f.write(result)
