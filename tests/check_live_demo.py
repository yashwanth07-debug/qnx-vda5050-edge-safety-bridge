"""Run actual CLI dashboard on ephemeral localhost port and assert final snapshot."""
import json, pathlib, signal, subprocess, tempfile, time, urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    p=subprocess.Popen(["python3","-m","simulator.scenario_runner.run","--serve","--port","0","--start-delay","0.3","--pause","0.2","--evidence-dir",tmp],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        line=p.stdout.readline();assert line.startswith("Dashboard: "),line
        url=line.strip().split(" ",1)[1];client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with client.open(url,timeout=2) as page:assert "VDA5050 Safety Bridge" in page.read().decode()
        deadline=time.monotonic()+12;observed=set()
        while time.monotonic()<deadline:
            with client.open(url+"/api/state",timeout=2) as f:ds=json.load(f)
            observed.update(e.get("state") for e in ds["events"] if e.get("state"))
            if ds.get("scenario_results") and not ds["running"]:break
            time.sleep(.08)
        else:raise AssertionError("no completed snapshot")
        assert set(["PASS","REJECT","HOLD","SAFE_STOP"])<=observed,observed
        assert ds["bridge"]["state"]=="SAFE_STOP" and len([r for r in ds["scenario_results"] if not r.get("supplemental")])==7 and any(r["scenario"]=="H" and r["passed"] for r in ds["scenario_results"])
        print("PASS real CLI + local HTTP dashboard: observed",sorted(observed),"; final SAFE_STOP; 7 required scenario results + H freeze")
    finally:
        p.send_signal(signal.SIGINT)
        try:p.wait(3)
        except subprocess.TimeoutExpired:p.terminate();p.wait()
