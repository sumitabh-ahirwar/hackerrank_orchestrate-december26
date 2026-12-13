"""Read-only release inspection. No inputs are written back or embedded in the solution."""
import csv, sys,sqlite3,json,collections,re
from pathlib import Path
from PIL import Image
import av
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evidence import DATA,WORK,load_requests,atomic

def inventory():
    summary={}
    for path in DATA.rglob("*"):
        if path.is_file():
            with path.open("rb") as f:
                header=f.read(128)
            assert header and not header.startswith(b"version https://git-lfs"),path
    linked=set()
    for path in DATA.glob("*.sqlite"):
        with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as db:
            assert db.execute("pragma quick_check").fetchone()[0]=="ok"
            db.execute("pragma query_only=on")
            for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                cols=[x[1] for x in db.execute(f"pragma table_info({name})")]
                counts=db.execute("select "+",".join(f"count(distinct {col})" for col in cols)+" from "+name).fetchone()
                summary[name]={"rows":db.execute("select count(*) from "+name).fetchone()[0],"distinct":dict(zip(cols,counts)),"indices":[[c[2] for c in db.execute(f"pragma index_info('{idx[1]}')")] for idx in db.execute(f"pragma index_list({name})")],"foreign_keys":db.execute(f"pragma foreign_key_list({name})").fetchall()}
                assert summary[name]["rows"]>0
                if name=="ads":
                    for pathlist, in db.execute("select media_path from ads"):
                        linked.update(pathlist.splitlines())
    media={p.relative_to(DATA).as_posix() for p in (DATA/"media").rglob("*") if p.is_file()}
    assert not linked-media,linked-media
    stats=collections.Counter()
    for file in sorted(media):
        path=DATA/file
        if file.endswith(".jpg"):
            with Image.open(path) as im:im.load()
            stats["stills"]+=1
        else:
            with av.open(str(path)) as src:
                src.streams.video[0].thread_count=2
                n=sum(1 for f in src.decode(video=0) if f.pts is not None)
                assert n,path
                stats["frames"]+=n
                stats["videos"]+=1
    stats["linked"]=len(linked)
    summary["media"]=dict(stats)
    for sample in (True,False):
        rows=load_requests(sample)
        assert len({r["case_id"] for r in rows})==len(rows)==(37 if sample else 500)
        summary["sample" if sample else "scored"]={k:dict(collections.Counter(r[k] for r in rows)) for k in ("objective","secondary_operator","campaign_id")}
    atomic(WORK/"inventory.json",json.dumps(summary,indent=2))
    print(stats,"tables",len(summary)-3)
if __name__=="__main__":inventory()
