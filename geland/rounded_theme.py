"""Scalable rounded ttk elements, retaining native keyboard and state behavior."""
import math
import tkinter as tk


def install(root, style):
    images = []
    # Tk repeats the center and edges; a 5px tile causes thousands of GDI
    # copies per stretched panel. Larger tiles retain the same corner radius.
    # Background elements use explicit zero minimum sizes below.
    def rounded(name, fill, edge, radius=8, tile=5):
        horizontal,vertical=(tile,tile) if isinstance(tile,int) else tile
        width,height=radius*2+horizontal,radius*2+vertical
        image = tk.PhotoImage(master=root, width=width, height=height)
        for y in range(height):
            pixels=[];start=None
            for x in range(width):
                dx = max(radius - x, x - (width - radius - 1), 0)
                dy = max(radius - y, y - (height - radius - 1), 0)
                distance = math.hypot(dx, dy)
                if distance <= radius:
                    if start is None:start=x
                    pixels.append(edge if distance > radius - 1 else fill)
            if pixels:image.put('{'+ ' '.join(pixels)+'}',(start,y))
        images.append(image)
        return image
    normal = rounded('button', '#292b27', '#655b46', tile=(256,64))
    hover = rounded('hover', '#37382e', '#b19764', tile=(256,64))
    disabled = rounded('disabled', '#20252b', '#343b45', tile=(256,64))
    primary = rounded('primary', '#c4a770', '#d1b579', tile=(256,64))
    primary_hover = rounded('primary_hover', '#dfc38a', '#dfc38a', tile=(256,64))
    field = rounded('field', '#252d38', '#46505c', tile=(256,64))
    focus = rounded('focus', '#252d38', '#b19764', tile=(256,64))
    for name, image, active in [('GE.Button', normal, hover), ('GE.Primary', primary, primary_hover)]:
        style.element_create(name, 'image', image, ('disabled', disabled), ('pressed', active), ('active', active), width=0,height=0,border=8, padding=0, sticky='nsew')
    for name, element in [('TButton', 'GE.Button'), ('Primary.TButton', 'GE.Primary')]:
        style.layout(name, [(element, {'sticky':'nswe', 'children':[('Button.padding', {'sticky':'nswe', 'children':[('Button.label', {'sticky':'nswe'})]})]})])
        style.configure(name, borderwidth=0, padding=(14, 8), background='#11151b')
        style.map(name,background=[('active','#11151b'),('!active','#11151b')])
    style.element_create('GE.Field', 'image', field, ('focus', focus), width=0,height=0,border=8, padding=0, sticky='nsew')
    arrow=tk.PhotoImage(master=root,width=22,height=18)
    for i in range(5):
        for thickness in (0,1):
            arrow.put('#d1b579',(5+i,6+i+thickness));arrow.put('#d1b579',(13-i,6+i+thickness))
    images.append(arrow)
    style.element_create('GE.downarrow','image',arrow,sticky='')
    for name, child in [('TEntry', 'Entry'), ('TCombobox', 'Combobox')]:
        children = [(child+'.padding', {'sticky':'nswe', 'children':[(child+'.textarea', {'sticky':'nswe'})]})]
        if child == 'Combobox': children.insert(0, ('GE.downarrow', {'side':'right','sticky':'ns'}))
        style.layout(name, [('GE.Field', {'sticky':'nswe','children':children})])
        style.configure(name, fieldbackground='#252d38', background='#11151b', borderwidth=0)
    style.map('TCombobox', fieldbackground=[('readonly','#252d38'), ('disabled','#20252b')], selectbackground=[('readonly','#252d38')])
    thumb = rounded('thumb', '#858985', '#858985', 5)
    thumb_hover = rounded('thumb_hover', '#b5b7ac', '#b5b7ac', 5)
    style.element_create('GE.thumb', 'image', thumb, ('active', thumb_hover), border=3, padding=(0,8), sticky='nswe')
    style.layout('Vertical.TScrollbar', [('Vertical.Scrollbar.trough', {'sticky':'ns','children':[('GE.thumb', {'expand':'1','sticky':'nswe'})]})])
    style.configure('Vertical.TScrollbar', background='#171d25', troughcolor='#171d25', borderwidth=0, arrowsize=11, width=11)
    panel = rounded('panel', '#1a2029', '#353e49', 8, tile=256)
    style.element_create('GE.Panel', 'image', panel, width=0,height=0,border=8, padding=0, sticky='nswe')
    style.layout('Panel.TFrame', [('GE.Panel', {'sticky':'nswe'})])
    style.configure('Panel.TFrame', borderwidth=0,background='#11151b')
    style.layout('FlatPanel.TFrame', [])
    style.configure('FlatPanel.TFrame', background='#1a2029')
    style.configure('Panel.TRadiobutton', background='#1a2029', foreground='#e9e3d7',font=('Microsoft JhengHei UI',11,'bold'),wraplength=220)
    style.map('Panel.TRadiobutton',background=[('active','#1a2029'),('!active','#1a2029')],foreground=[('active','#e9e3d7'),('!active','#e9e3d7')])
    style.map('TRadiobutton',background=[('active','#11151b')],foreground=[('active','#e9e3d7')])
    style.layout('Quiet.TButton',[('Button.padding',{'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})])
    style.configure('Quiet.TButton',background='#1a2029',foreground='#d1b579',padding=(5,2),font=('Microsoft JhengHei UI',9))
    style.map('Quiet.TButton',background=[('active','#1a2029'),('!active','#1a2029')],foreground=[('active','#ead3a2')])
    # Larger targets with the existing small font; draw backgrounds once only.
    card_action=rounded('card_action','#252d38','#46505c',8,tile=(256,64))
    card_hover=rounded('card_action_hover','#303943','#b19764',8,tile=(256,64))
    style.element_create('GE.CardAction','image',card_action,('disabled',disabled),('active',card_hover),width=0,height=0,border=8,padding=0,sticky='nswe')
    style.layout('CardAction.TButton',[('GE.CardAction',{'sticky':'nswe','children':[('Button.padding',{'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})]})])
    style.configure('CardAction.TButton',background='#1a2029',foreground='#d1b579',padding=(15,10),font=('Microsoft JhengHei UI',9))
    style.map('CardAction.TButton',foreground=[('disabled','#aca99f'),('active','#ead3a2')])
    style.configure('Update.TButton',padding=(10,7),font=('Microsoft JhengHei UI',9))
    style.configure('File.Panel.TCheckbutton',padding=(8,9),font=('Microsoft JhengHei UI',9))
    # Draw an explicit tick rather than the platform theme's ambiguous filled square.
    unchecked=rounded('unchecked','#18202a','#8993a0',6)
    checked=rounded('checked','#d1b579','#d1b579',6)
    check_disabled=rounded('check_disabled','#232a34','#4d5661',6)
    selected_disabled=rounded('selected_disabled','#7c755f','#7c755f',6)
    def tick(image,color):
        points=[(4,8),(7,11),(13,5)]
        for (x0,y0),(x1,y1) in zip(points,points[1:]):
            steps=max(abs(x1-x0),abs(y1-y0))
            for i in range(steps+1):
                x=round(x0+(x1-x0)*i/steps);y=round(y0+(y1-y0)*i/steps)
                for dx,dy in ((0,0),(1,0),(0,1)):image.put(color,(x+dx,y+dy))
    tick(checked,'#151b23');tick(selected_disabled,'#222832')
    def indicator_gap(image):
        result=tk.PhotoImage(master=root,width=image.width()+9,height=image.height())
        root.tk.call(str(result),'copy',str(image),'-to',0,0)
        images.append(result);return result
    unchecked,checked,check_disabled,selected_disabled=map(indicator_gap,(unchecked,checked,check_disabled,selected_disabled))
    style.element_create('GE.Check','image',unchecked,('disabled','selected',selected_disabled),('disabled',check_disabled),('selected',checked),sticky='')
    style.layout('TCheckbutton',[('Checkbutton.padding',{'sticky':'nswe','children':[('GE.Check',{'side':'left','sticky':''}),('Checkbutton.label',{'side':'left','sticky':'w'})]})])
    style.configure('TCheckbutton',padding=(2,5),indicatormargin=(0,0,9,0))
    style.configure('Panel.TCheckbutton',background='#1a2029',foreground='#e9e3d7',font=('Microsoft JhengHei UI',9),wraplength=260)
    style.map('Panel.TCheckbutton',background=[('active','#1a2029'),('!active','#1a2029')],foreground=[('disabled','#aca99f'),('!disabled','#e9e3d7')])
    # Replace the raised notebook tabs, including inner management tabs.
    tab=rounded('tab','#171e27','#171e27',7,tile=(256,64))
    tab_selected=rounded('tab_selected','#32352f','#78613e',7,tile=(256,64))
    def inset(image):
        result=tk.PhotoImage(master=root,width=image.width()+8,height=image.height()+6)
        root.tk.call(str(result),'copy',str(image),'-to',4,3)
        images.append(result);return result
    tab=inset(tab);tab_selected=inset(tab_selected);tab_hover=inset(rounded("tab_hover","#242d36","#46505c",7,tile=(256,64)))
    style.element_create('GE.tab','image',tab,('selected',tab_selected),('active',tab_hover),width=0,height=0,border=8,padding=0,sticky='nswe')
    style.layout('TNotebook.Tab',[('GE.tab',{'sticky':'nswe','children':[('Notebook.padding',{'sticky':'nswe','children':[('Notebook.label',{'sticky':'nswe'})]})]})])
    style.configure('TNotebook.Tab',padding=(17,9),borderwidth=0,focuscolor='#d1b579')
    style.map('TNotebook.Tab',background=[('selected','#11151b'),('!selected','#11151b')],foreground=[('selected','#ead3a2'),('!selected','#aca99f')],padding=[('selected',(17,9)),('!selected',(17,9))],expand=[('selected',(0,0,0,0)),('!selected',(0,0,0,0))])
    style.configure('TNotebook',tabmargins=(0,4,0,10))
    root._rounded_theme_images = images
    if root.tk.call('tk', 'windowingsystem') == 'win32':
        def round_window():
            try:
                import ctypes
                hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
                preference = ctypes.c_int(2)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(preference), ctypes.sizeof(preference))
            except (AttributeError, OSError):
                pass
        root.after_idle(round_window)
