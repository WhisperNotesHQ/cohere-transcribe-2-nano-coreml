from pathlib import Path
import hashlib,sys,json,importlib.util,zipfile,copy,struct
# Use the official protobuf module from coremltools without loading training frameworks.
pkg=Path(importlib.util.find_spec("coremltools").origin).parent
sys.path.insert(0,str(pkg))
from proto import Model_pb2
