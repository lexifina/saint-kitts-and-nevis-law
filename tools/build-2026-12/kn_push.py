"""Publish a rebuilt branch of saint-kitts-and-nevis-law as main, streamed (fleet publishing standard, 12-03).

    python -X utf8 kn_push.py <local branch> [--expect <remote main sha>]

1. backup: the remote main as it is now goes to refs/backup/pre-knfleet-<UTC date>-<sha7> (hidden ref, not a branch);
2. the branch's commits go oldest first, in chunks of max(100, n/40), to refs/staging/knfleet/saint-kitts-and-nevis-law;
3. main moves with --force-with-lease=main:<expected sha> (fast-forward pushes need no lease); staging is deleted;
4. ls-remote must show main at the branch tip.
Each push takes a machine-wide push slot (%LOCALAPPDATA%/gitlaw/push-slots/slot0..9.lock) and has a 1800 s timeout,
3 attempts. Windows OpenSSH, BatchMode."""
from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
import time
from pathlib import Path

W = Path.home() / 'Documents' / 'knfleet'
REPO = W / 'repo'
REMOTE = 'git@github.com:lexifina/saint-kitts-and-nevis-law.git'
STAGING = 'refs/staging/knfleet/saint-kitts-and-nevis-law'
SLOTS = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'gitlaw' / 'push-slots'
ENV = dict(os.environ, GIT_SSH_COMMAND='C:/Windows/System32/OpenSSH/ssh.exe -o BatchMode=yes -o ServerAliveInterval=15 '
                                       '-o ServerAliveCountMax=4 -o ConnectTimeout=30')
LOG = W / 'logs' / 'push.log'


def log(m: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open('a', encoding='utf-8') as f:
        f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')
    print(m, flush=True)


def git(*a: str, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(['git', '-C', str(REPO), *a], capture_output=True, text=True, env=ENV, timeout=timeout)


def alive(pid: int) -> bool:
    r = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True)
    return str(pid) in r.stdout


def take_slot() -> Path:
    SLOTS.mkdir(parents=True, exist_ok=True)
    while True:
        for i in range(10):
            p = SLOTS / f'slot{i}.lock'
            try:
                fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return p
            except FileExistsError:
                try:
                    pid = int(p.read_text().strip() or 0)
                except (OSError, ValueError):
                    pid = 0
                if pid and not alive(pid):
                    try:
                        p.unlink()
                    except OSError:
                        pass
        time.sleep(10)


def push(*refspecs: str, extra: tuple = ()) -> bool:
    for attempt in range(3):
        slot = take_slot()
        try:
            r = git('push', *extra, REMOTE, *refspecs, timeout=1800)
        except subprocess.TimeoutExpired:
            r = subprocess.CompletedProcess([], 1, '', 'timeout')
        finally:
            slot.unlink(missing_ok=True)
        if r.returncode == 0:
            return True
        log(f'push {refspecs} attempt {attempt + 1} failed: {r.stderr.strip()[-300:]}')
        time.sleep(30)
    return False


def remote_main() -> str:
    out = git('ls-remote', REMOTE, 'refs/heads/main').stdout.split()
    return out[0] if out else ''


def main() -> None:
    branch = sys.argv[1]
    tip = git('rev-parse', branch).stdout.strip()
    cur = remote_main()
    if '--expect' in sys.argv and cur != sys.argv[sys.argv.index('--expect') + 1]:
        log(f'STOP: remote main is {cur}, not the expected base'); sys.exit(2)
    if cur == tip:
        log('main already at tip'); return
    ff = git('merge-base', '--is-ancestor', cur, tip).returncode == 0
    if not ff:
        git('fetch', '-q', REMOTE, f'+refs/heads/main:refs/remotes/origin/main')
        bk = f'refs/backup/pre-knfleet-{dt.datetime.now(dt.timezone.utc):%Y-%m-%d}-{cur[:7]}'
        if not push(f'{cur}:{bk}'):
            log('STOP: backup push failed'); sys.exit(3)
        log(f'backup {bk} = {cur}')
    commits = git('rev-list', '--reverse', tip, f'^{cur}' if ff else tip).stdout.split()
    n = len(commits)
    chunk = max(100, n // 40)
    for i in range(chunk - 1, n + chunk - 1, chunk):
        c = commits[min(i, n - 1)]
        if not push(f'{c}:{STAGING if not ff else "refs/heads/main"}', extra=('--force',) if not ff else ()):
            log(f'STOP: chunk push failed at {min(i + 1, n)}/{n}'); sys.exit(4)
        log(f'{"streamed" if not ff else "appended"} {min(i + 1, n)}/{n}')
    if not ff:
        if not push(f'{tip}:refs/heads/main', extra=(f'--force-with-lease=refs/heads/main:{cur}',)):
            log('STOP: main move failed'); sys.exit(5)
        push(f':{STAGING}')
    got = remote_main()
    log(f'main {"OK" if got == tip else "MISMATCH"} {got} (tip {tip})')
    if got != tip:
        sys.exit(6)


if __name__ == '__main__':
    main()
