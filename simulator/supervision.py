"""Bounded restart policy for the owned simulated process."""
from dataclasses import dataclass
@dataclass
class RestartPolicy:
    maximum:int
    backoff_ms:int
    count:int=0
    due:float|None=None
    reason:str=""
    exhausted:bool=False
    def schedule(self,now,reason):
        self.reason=reason
        if self.count>=self.maximum:
            self.due=None;self.exhausted=True;return False
        self.due=now+self.backoff_ms*(2**self.count)/1000
        return True
    def ready(self,now):
        return self.due is not None and now>=self.due and not self.exhausted
    def consume(self):
        if self.due is None or self.count>=self.maximum:raise RuntimeError("restart not scheduled")
        self.count+=1;self.due=None
