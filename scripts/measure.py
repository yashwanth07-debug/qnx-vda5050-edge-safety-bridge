"""Measure host-side run without external tools."""
import pathlib, resource, subprocess, sys, time, json
root=pathlib.Path(__file__).resolve().parents[1]
started=time.perf_counter()
p=subprocess.run([str(root/"scripts/demo.sh"),"--once"],cwd=root,capture_output=True,text=True)
duration=time.perf_counter()-started
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
(root/"evidence/demo-console.txt").write_text(p.stdout+p.stderr)
metrics={"wall_seconds":round(duration,3),"cpu_user_seconds":round(usage.ru_utime,3),"cpu_system_seconds":round(usage.ru_stime,3),"max_child_rss_kib":usage.ru_maxrss,"measurement_note":"Linux RUSAGE_CHILDREN maximum individual child RSS; not aggregate concurrent memory and not QNX performance.","exit_code":p.returncode}
(root/"evidence/resource-use.txt").write_text(json.dumps(metrics,indent=2)+"\n")
print(p.stdout,metrics)
sys.exit(p.returncode)
