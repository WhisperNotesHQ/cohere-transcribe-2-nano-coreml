"""Run the pinned materializer with its own module directory available in isolated Python."""
from pathlib import Path
import runpy,sys
here=Path(__file__).resolve().parent/'evaluation'
sys.path.insert(0,str(here))
runpy.run_path(str(here/'materialize.py'),run_name='__main__')
