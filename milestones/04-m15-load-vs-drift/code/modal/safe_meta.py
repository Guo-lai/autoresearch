"""Decode only engineering top-level fields; skip all other JSON values."""
import json
FIELDS={'dataset','subject','session','drop_run','status','error','fingerprint','R_REPS','N_PERM'}
def metadata(raw):
    text=raw.decode() if isinstance(raw,bytes) else raw
    dec=json.JSONDecoder(); out={}; i=0; n=len(text)
    def ws(j):
        while j<n and text[j].isspace(): j+=1
        return j
    i=ws(i); assert text[i]=='{'; i+=1
    while True:
        i=ws(i)
        if text[i]=='}':
            assert ws(i+1)==n
            return out
        key,i=dec.raw_decode(text,i); i=ws(i); assert text[i]==':'; i=ws(i+1)
        start=i; depth=0; quoted=False; escaped=False
        while i<n:
            c=text[i]
            if quoted:
                if escaped: escaped=False
                elif c=='\\': escaped=True
                elif c=='"': quoted=False
            elif c=='"': quoted=True
            elif c in '[{': depth+=1
            elif c in ']}':
                if depth==0: break
                depth-=1
            elif c==',' and depth==0: break
            i+=1
        assert not quoted and depth==0
        if key in FIELDS: out[key]=json.loads(text[start:i])
        i=ws(i)
        if text[i]==',': i+=1
        else: assert text[i]=='}'
