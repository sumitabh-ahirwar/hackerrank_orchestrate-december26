"""Clean staging and local verification only. Does not transmit artifacts."""
import hashlib,os,re,shutil,sys,zipfile,tempfile,subprocess,json,csv
from pathlib import Path
from datetime import datetime,timezone
CODE=Path(__file__).resolve().parents[1]
ROOT=CODE.parent
sys.path.insert(0,str(CODE/"evaluation"))
from main import evaluate
from audit import digest,WORK
MAX=52428800
SENSITIVE=re.compile(rb"(?i)(?:sk-[A-Za-z0-9_-]{24,}|hf_[a-zA-Z0-9]{24,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:api[_-]?key|password|access_token)\s*[=:]\s*['\x22]?[a-zA-Z0-9_-]{12,})")

def build():
    os.chdir(ROOT)
    run,data,_=evaluate(False)
    if any(e for _,_,_,e,_ in data):raise ValueError("Resolve mechanical failures first")
    for name,sha in run["inputs"].items():
        if name.startswith(("dataset/","code/")) and digest((ROOT/name).read_bytes())!=sha:
            raise ValueError("Rerun after changed input "+name)
    report=(CODE/"evaluation/evaluation.md").read_text(encoding="utf8")
    usage=(CODE/"evaluation/usage_report.md").read_text(encoding="utf8")
    if not (all(run["run_id"] in s and run["output_sha256"] in s for s in (report,usage))):raise ValueError("Integrity check failed at 22")
    if not (len(re.findall(r"^\|case_\d+\|(?:PASS|REVIEW)\|",report,re.M))==len(data)):raise ValueError("Integrity check failed at 23")
    if not (len(re.findall(r" · detected · ",report))==7):raise ValueError("Integrity check failed at 24")
    files=["README.md","requirements.txt","config.example","traces/cases.jsonl","traces/run.json","evaluation/evaluation.md","evaluation/usage_report.md"]
    for base in (CODE,CODE/"evaluation",CODE/"tests"):
        files.extend(f.relative_to(CODE).as_posix() for f in base.glob("*.py"))
    now=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    stage=ROOT/"submission-stage"
    archive=ROOT/"code.zip"
    WORK.mkdir(exist_ok=True)
    for item in (stage,archive):
        if item.exists():
            if item.resolve().parent!=ROOT.resolve() or item.is_symlink():raise ValueError(item)
            item.rename(WORK/(item.name+"-"+now))
    stage.mkdir()
    for member in sorted(files):
        origin=CODE/member
        if origin.is_symlink() or SENSITIVE.search(origin.read_bytes()):raise ValueError(member)
        target=stage/member
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(origin,target)
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for file in sorted(files):z.write(stage/file,file)
    with zipfile.ZipFile(archive) as z:
        if not (z.testzip() is None and z.namelist()==sorted(files)):raise ValueError("Integrity check failed at 46")
        with tempfile.TemporaryDirectory(dir=WORK) as clean:
            extracted=Path(clean)/"code"
            z.extractall(extracted)
            for member in files:
                if not ((extracted/member).read_bytes()==(CODE/member).read_bytes()):raise ValueError("Integrity check failed at 51")
            # Test a clean extraction with the release inputs mounted in a temporary tree.
            dataset=Path(clean)/"dataset"
            # A scored case must run even when no sample inputs or answers exist.
            shutil.copytree(ROOT/"dataset",dataset,ignore=shutil.ignore_patterns("sample*.csv"))
            if list(dataset.glob("sample*.csv")):raise ValueError("sample isolation")
            env={**os.environ,"CAMPAIGN_MODELS":str(Path(os.getenv("CAMPAIGN_MODELS",".work/models")).resolve())}
            run_case=data[0][0]["case_id"]
            subprocess.run([sys.executable,"code/main.py","--case",run_case],cwd=clean,env=env,check=True)
            with (Path(clean)/".work"/(run_case+".csv")).open(encoding="utf8") as stream:
                one=next(csv.DictReader(stream))
            with (ROOT/"output.csv").open(encoding="utf8") as stream:
                if not (one==next(csv.DictReader(stream))):raise ValueError("Integrity check failed at 61")
    if not (not SENSITIVE.search((ROOT/"output.csv").read_bytes())):raise ValueError("Integrity check failed at 62")
    for f in (archive,ROOT/"output.csv"):
        if not (0<f.stat().st_size<=MAX):raise ValueError("Integrity check failed at 64")
        print(f.name,f.stat().st_size,digest(f.read_bytes()))
    print("Verified members",len(files))
if __name__=="__main__":build()
