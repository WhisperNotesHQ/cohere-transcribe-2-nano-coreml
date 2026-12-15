"""Physical footprint snapshots from each process."""
def calc(ev):
    return {f"after_{i:02}_MiB":ev[i+1]["status"]["footprint"]/1048576 for i in (0,4,8,12,16)}
