"""Small static notification artwork; no redraw loop or animation."""
import math
import tkinter as tk

def update_icon(master,size=24):
 image=tk.PhotoImage(master=master,width=size,height=size)
 center=(size-1)/2;outer=size/2-1;inner=outer-1.5
 for y in range(size):
  for x in range(size):
   distance=math.hypot(x-center,y-center)
   if distance<=outer:image.put('#d1b579' if distance>=inner else '#20252b',(x,y))
 # An explicit exclamation mark stays clear at the existing small text size.
 left=round(center-1);right=left+3
 image.put('#f0d9a1',to=(left,5,right,14))
 image.put('#f0d9a1',to=(left,17,right,20))
 return image
