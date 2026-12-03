"""Small in-process failure limiter (single-process local pilot; resets on restart).
Keys are lower-cased usernames, applied identically whether or not the account exists, so lockout does not reveal accounts."""
import threading, time
from collections import deque

class RateLimited(Exception):pass

class Limiter:
    def __init__(self,max_events,window,clock=time.monotonic):
        self.max,self.window,self.clock=max_events,window,clock;self.events={};self.lock=threading.Lock()
    def _prune(self,key):
        q=self.events.setdefault(key,deque());cut=self.clock()-self.window
        while q and q[0]<=cut:q.popleft()
        return q
    def check(self,key):
        with self.lock:
            if len(self._prune(key))>=self.max:raise RateLimited('Too many attempts; try again later')
    def fail(self,key):
        with self.lock:self._prune(key).append(self.clock())
    def clear(self,key):
        with self.lock:self.events.pop(key,None)
    def reset(self):
        with self.lock:self.events.clear()
