"""Register the Windows Task Scheduler job running the scheduler tick every 15 minutes.

Phase 2, Task D:
    schtasks /Create /TN "GitGhost Scheduler" /SC MINUTE /MO 15
             /TR "<abs python> <abs pipeline\\scheduler.py> --tick" /F

Uses sys.executable so the task always runs this exact Python. Paths are
resolved from __file__, so the script works from any working directory.
Inner double quotes are embedded in the /TR value (subprocess escapes them as
\") so the space-containing paths survive schtasks' command-line parsing.
Prints schtasks /Query for the task so the reviewer can verify registration.

NOTE: running this script actually registers the task on this machine.
"""
import os
import subprocess
import sys

TASK_NAME = "GitGhost Scheduler"


def main():
    if os.name != "nt":
        sys.exit("schtasks is Windows-only; run this on Windows (Git Bash ok).")

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    scheduler_py = os.path.join(repo_root, "pipeline", "scheduler.py")
    tr = '"%s" "%s" --tick' % (sys.executable, scheduler_py)

    create_cmd = ["schtasks", "/Create", "/TN", TASK_NAME,
                  "/SC", "MINUTE", "/MO", "15", "/TR", tr, "/F"]
    print(">", subprocess.list2cmdline(create_cmd))
    created = subprocess.run(create_cmd, capture_output=True, text=True)
    sys.stdout.write(created.stdout or "")
    sys.stderr.write(created.stderr or "")
    if created.returncode != 0:
        sys.exit(created.returncode)

    query_cmd = ["schtasks", "/Query", "/TN", TASK_NAME]
    print(">", subprocess.list2cmdline(query_cmd))
    queried = subprocess.run(query_cmd, capture_output=True, text=True)
    sys.stdout.write(queried.stdout or "")
    sys.stderr.write(queried.stderr or "")
    sys.exit(queried.returncode)


if __name__ == "__main__":
    main()
