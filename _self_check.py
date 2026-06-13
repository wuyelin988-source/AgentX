import subprocess, sys, os

print('=== Python ===')
print(f'  Path: {sys.executable}')
print(f'  Version: {sys.version.split()[0]}')

print('\n=== Python Packages ===')
try:
    pip_list = subprocess.check_output([sys.executable, '-m', 'pip', 'list', '--format=columns'], text=True, timeout=10)
    for l in pip_list.split('\n')[2:]:
        l = l.strip()
        if l:
            print(f'  {l[:70]}')
except Exception as e:
    print(f'  (pip list failed: {e})')

print('\n=== Disk ===')
import ctypes
free = ctypes.c_ulonglong(0)
ctypes.windll.kernel32.GetDiskFreeSpaceExW(ctypes.c_wchar_p(r'E:\\'), None, None, ctypes.byref(free))
print(f'  Free E: {free.value / 1024**3:.1f} GB')

print('\n=== Tools ===')
for cmd, label in [('node --version', 'Node'), ('git --version', 'Git')]:
    out = os.popen(cmd + ' 2>nul').read().strip()
    print(f'  {label}: {out or "not found"}')

chrome = os.path.exists(r'C:\Program Files\Google\Chrome\Application\chrome.exe')
print(f'  Chrome: {"YES" if chrome else "no"}')
