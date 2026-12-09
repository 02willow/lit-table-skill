"""isolate.py <work> <home> <hide1:hide2:..> -- cmd...   (Linux, unprivileged user+mount namespace)
Binds the run's work dir to /tmp/a9_agent/w and home to /tmp/a9_agent/home (identical paths for every
condition), masks the repo (gold!), other runs and the key file, then execs with no capabilities."""
import ctypes, os, sys
libc = ctypes.CDLL(None, use_errno=True)
def chk(r, what):
    if r != 0: raise OSError(ctypes.get_errno(), what)
def mount(s,t,fs,fl,d=None): chk(libc.mount(s and s.encode(),t.encode(),fs and fs.encode(),fl,d and d.encode()),"mount "+t)
work, home, hide = sys.argv[1:4]; cmd = sys.argv[sys.argv.index("--")+1:]
W, H = "/tmp/a9_agent/w", "/tmp/a9_agent/home"
for d in (W,H): os.makedirs(d, exist_ok=True)
u, g = os.getuid(), os.getgid()
chk(libc.unshare(0x10000000|0x00020000), "unshare")
open("/proc/self/setgroups","w").write("deny")
open("/proc/self/uid_map","w").write("%d %d 1"%(u,u)); open("/proc/self/gid_map","w").write("%d %d 1"%(g,g))
mount(None,"/",None,0x4000|0x40000)                 # MS_REC|MS_PRIVATE
mount(work,W,None,0x1000); mount(home,H,None,0x1000)  # MS_BIND
for p in filter(None,hide.split(":")):
    if os.path.isdir(p): mount("tmpfs",p,"tmpfs",0,"size=1m")
    elif os.path.exists(p): mount("/dev/null",p,None,0x1000)
os.chdir(W); os.execvpe(cmd[0],cmd,os.environ)
