"""Build a separate instrumented solver. Keep the benchmark binary untouched."""
from pathlib import Path
import shutil, sys, subprocess, os, json
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0,str(ROOT))
import solve
from concurrent.futures import ThreadPoolExecutor
src=ROOT/'sparrow'
dst=ROOT/'.tools/trace-engine'
def build():
    dst.mkdir(parents=True,exist_ok=True)
    for f in ('src','cli'):
        shutil.copytree(src/f,dst/f,dirs_exist_ok=True)
    for f in ('Cargo.toml','Cargo.lock','README.md','LICENSE'):
        shutil.copy2(src/f,dst/f)
    def edit(f,old,new):
        p=dst/'src'/f;s=p.read_text();assert s.count(old)==1,old
        p.write_text(s.replace(old,new))
    edit('sample/search.rs','for dt in crate::boundary::samples(l,item) {','''let probes=crate::boundary::samples(l,item);
        eprintln!("BOUNDARY {}",probes.len());
        for dt in probes {''')
    edit('optimizer/lbf.rs','let (best_sample, _) = search_placement','let (best_sample, evaluations) = search_placement')
    edit('optimizer/lbf.rs','        match best_sample {','''        let loss = match best_sample {Some((_,SampleEval::Clear{loss}))=>Some(loss), _=>None};
        eprintln!("TRY {}", serde_json::json!([item.external_id(),self.prob.strip_width(),evaluations,loss]));
        match best_sample {''')
    edit('optimizer/lbf.rs','self.prob.place_item(placement);','''self.prob.place_item(placement);
                let snap=self.prob.save();
                let ext=jagua_rs::probs::spp::io::export(&snap,snap.time_stamp);
                eprintln!("PLACE {}",serde_json::to_string(ext.layout.placed_items.last().unwrap()).unwrap());''')
    edit('bin/block.rs','self.last.is_some_and(|t| t.elapsed().as_millis() < 300)','self.last.is_some_and(|t| t.elapsed().as_millis() < 55)')
    edit('bin/block.rs','let ext = export(s, self.start);','''let ext = export(s, self.start);
        eprintln!("FRAME {}",serde_json::json!([format!("{:?}",event),self.start.elapsed().as_secs_f64(),ext.strip_width,ext.layout.placed_items]));''')
    subprocess.run(['cargo','build','--offline','--locked','--release','-p','sparrow','--bin','block','-j','6'],cwd=dst,check=True)
def capture(f):
    for mode in 'AD':
        folder=ROOT/'results/recorded'/Path(f).stem/mode
        if (folder/'verified.json').exists():continue
        m=solve.solve(ROOT/'data/train'/f,folder,mode=mode,scale=.1)
        assert all(b.get('source')=='solution' for b in m['blocks'].values()),m
        assert m['n']>0
        solve.save(folder/'verified.json',dict(n=m['n'],wall=m['seconds']))
        print(f,mode,m['n'],round(m['seconds'],2),flush=True)
if __name__=='__main__':
    build()
    solve.ENGINE=dst/'target/release/block'
    files=json.loads((ROOT/'results/standard/manifest.json').read_text())['files']
    files.sort(key=lambda f:('794' not in f, f))
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(capture,files))
