"""Asynchronous bounded operations. No shell, model command or general process API."""
from dataclasses import dataclass,field
import threading
from PySide6.QtCore import QObject,Signal,QProcess
from .tool_files import read_snapshot,save_new,check_cancel,ToolCancelled
from .tools_core import ReadPlan,SavePlan,CalculatorPlan,calculator_program,target

@dataclass(frozen=True)
class ToolResult:
    action:str
    outcome:str
    target:str
    message:str
    value:object=field(default=None,repr=False)


def launch_calculator(program):
    if program!=calculator_program():raise ValueError('Only the system Windows Calculator launcher is permitted.')
    started,pid=QProcess.startDetached(program,[])
    if not started:raise OSError('Windows did not accept the Calculator launch request.')
    return f'Windows accepted the Calculator launch request (process {pid}). This does not verify that its window appeared.'


def execute(plan,cancel,launcher=launch_calculator):
    check_cancel(cancel)
    if type(plan) is ReadPlan:
        value=read_snapshot(plan,cancel);return ToolResult(plan.action,'Completed',plan.path,'Read a local text snapshot; nothing was sent or added to the draft.',value)
    if type(plan) is SavePlan:
        path=save_new(plan,cancel);return ToolResult(plan.action,'Saved',path,'Created the reviewed UTF-8 note without overwriting another file.')
    if type(plan) is CalculatorPlan:
        check_cancel(cancel);message=launcher(plan.program)
        return ToolResult(plan.action,'Launch requested',plan.program,message)
    raise ValueError('Unsupported tool action.')

class ToolRunner(QObject):
    finished=Signal(object)
    def __init__(self,gate,parent=None,launcher=launch_calculator):
        super().__init__(parent);self.gate=gate;self.launcher=launcher;self.active=None;self.cancel_event=None;self.thread=None
        self.finished.connect(self._settled)
    @property
    def busy(self):return self.active is not None
    def submit(self,plan,permit):
        if self.busy:raise ValueError('Wait for the current tool action to finish cancelling.')
        plan=self.gate.consume(plan,permit);self.active=plan;self.cancel_event=threading.Event()
        event=self.cancel_event
        def work():
            try:result=execute(plan,event,self.launcher)
            except ToolCancelled:result=ToolResult(plan.action,'Cancelled',target(plan),'Cancellation completed before publication/launch. Any read snapshot was discarded.')
            except (OSError,ValueError) as error:result=ToolResult(plan.action,'Failed',target(plan),str(error))
            except Exception:result=ToolResult(plan.action,'Failed',target(plan),'The action could not complete. No success is claimed; inspect the selected file or system app and retry.')
            try:self.finished.emit(result)
            except RuntimeError:pass # Application shutdown; never keep a process alive for a GUI callback.
        self.thread=threading.Thread(target=work,name='SenecaReviewedTool',daemon=True);self.thread.start()
    def _settled(self,result):self.active=None;self.cancel_event=None
    def cancel(self):
        if self.cancel_event:self.cancel_event.set()
    def shutdown(self):
        self.gate.revoke();self.cancel()
        # A bounded wait lets normal local writes clean up while Quit stays recoverable.
        if self.thread and self.thread.is_alive():self.thread.join(timeout=1)
