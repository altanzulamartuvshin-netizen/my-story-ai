"""OS-held process lock: automatically released when the process exits."""
import contextlib, os
from pathlib import Path
@contextlib.contextmanager
def exclusive(data):
    data=Path(data);data.mkdir(parents=True,exist_ok=True,mode=0o700)
    f=open(data/'.instance.lock','a+b')
    try:
        if os.name=='nt':
            import msvcrt
            if f.tell()==0:f.write(b'0');f.flush()
            f.seek(0)
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise RuntimeError('Stop the running local studio first') from None
        else:
            import fcntl
            try:fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise RuntimeError('Stop the running local studio first') from None
        yield
    finally:f.close()
