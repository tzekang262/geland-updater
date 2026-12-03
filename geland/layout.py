"""Coalesce native resize bursts without starving the final layout."""
class LayoutTask:
    def __init__(self,widget,callback,delay=32):
        self.widget=widget;self.callback=callback;self.delay=delay;self.pending=None;self.args=()
        widget.bind('<Destroy>',self.destroy,add='+')
    def schedule(self,*args):
        self.args=args
        if self.pending is None:self.pending=self.widget.after(self.delay,self.flush)
    def flush(self):
        self.pending=None
        if self.widget.winfo_exists():self.callback(*self.args)
    def destroy(self,event):
        if event.widget is self.widget and self.pending is not None:
            self.widget.after_cancel(self.pending);self.pending=None

def wrap_label(label,width):
    width=max(160,int(width))
    if int(float(label.cget('wraplength') or 0))!=width:label.configure(wraplength=width)
