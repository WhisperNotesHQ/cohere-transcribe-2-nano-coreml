import re,unicodedata as ud

MARKERS=re.compile(r"(?i)(?:<(?:noise|music|laughter|applause|cough|breath)>|\[(?:noise|music|laughter|applause|cough|breath)\]|\((?:noise|music|laughter|applause|cough|breath)\))")

def units(text,lang):
    s=MARKERS.sub(" ",ud.normalize("NFKC",text).casefold())
    clean=[]
    for i,ch in enumerate(s):
        if ch in "'’ʼ＇":
            ch="'" if i and i+1<len(s) and s[i-1].isalpha() and s[i+1].isalpha() else " "
        elif ud.category(ch)[0] in "PS":
            ch=" "
        clean.append(ch)
    result="".join(clean).split()
    return list("".join(result)) if lang in ("zh","ja","ko") else result

def distance(a,b):
    # Trim identical ends for nearly matched results. Validate this shortcut in selftest.
    i=0
    while i<min(len(a),len(b)) and a[i]==b[i]:i+=1
    n,m=len(a),len(b)
    while n>i and m>i and a[n-1]==b[m-1]:n-=1;m-=1
    a,b=a[i:n],b[i:m]
    if not a or not b:return len(a)+len(b)
    old=list(range(len(a)+1))
    for j,y in enumerate(b,1):
        col=[j]
        for k,x in enumerate(a,1):
            col.append(min(old[k]+1,col[-1]+1,old[k-1]+int(x!=y)))
        old=col
    return old[-1]
