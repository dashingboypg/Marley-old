"""Start a bot's ledger fresh, so its grid is laid again from the real Delta position at the current Step.

    python reset_ledger.py SECRET_NAME            (bot must be stopped, its orders cancelled)

Backs up the old ledger files into state-SECRET_NAME/backup-<time>/ first. The old history
(cycles done, net profit) starts again from zero; the backup keeps it. Nothing on Delta is touched.
"""
import glob, os, shutil, subprocess, sys, time

if len(sys.argv) != 2:
    sys.exit(__doc__)
name = sys.argv[1]
here = os.path.dirname(os.path.abspath(__file__))
d = os.path.join(here, f"state-{name}")
if not os.path.isdir(d):
    sys.exit(f"no folder {d}")
run = subprocess.run(["systemctl", "is-active", f"superbot@{name}"], capture_output=True, text=True).stdout.strip()
if run == "active":
    sys.exit(f"superbot@{name} is still running. Run: bot stop {name}   and try again.")
files = [f for f in glob.glob(os.path.join(d, "*.json")) if not f.endswith("control.json")]
if not files:
    sys.exit("nothing to reset")
b = os.path.join(d, "backup-" + time.strftime("%Y%m%d-%H%M%S"))
os.makedirs(b)
for f in files:
    shutil.move(f, b)
print(f"moved {len(files)} file(s) to {b}")
print(f"now run: bot preview {name}   then: bot start {name}")
