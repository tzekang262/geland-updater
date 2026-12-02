"""Scalable rounded ttk elements, retaining native keyboard and state behavior."""
import math
import tkinter as tk


def install(root, style):
    images = []
    def rounded(name, fill, edge, radius=8):
        size = radius * 2 + 5
        image = tk.PhotoImage(master=root, width=size, height=size)
        for y in range(size):
            for x in range(size):
                dx = max(radius - x, x - (size - radius - 1), 0)
                dy = max(radius - y, y - (size - radius - 1), 0)
                distance = math.hypot(dx, dy)
                if distance <= radius:
                    image.put(edge if distance > radius - 1 else fill, (x, y))
        images.append(image)
        return image
    normal = rounded('button', '#292b27', '#655b46')
    hover = rounded('hover', '#37382e', '#b19764')
    disabled = rounded('disabled', '#20252b', '#343b45')
    primary = rounded('primary', '#c4a770', '#d1b579')
    primary_hover = rounded('primary_hover', '#dfc38a', '#dfc38a')
    field = rounded('field', '#252d38', '#46505c')
    focus = rounded('focus', '#252d38', '#b19764')
    for name, image, active in [('GE.Button', normal, hover), ('GE.Primary', primary, primary_hover)]:
        style.element_create(name, 'image', image, ('disabled', disabled), ('pressed', active), ('active', active), border=9, sticky='nsew')
    for name, element in [('TButton', 'GE.Button'), ('Primary.TButton', 'GE.Primary')]:
        style.layout(name, [(element, {'sticky':'nswe', 'children':[('Button.padding', {'sticky':'nswe', 'children':[('Button.label', {'sticky':'nswe'})]})]})])
        style.configure(name, borderwidth=0, padding=(14, 9))
    style.element_create('GE.Field', 'image', field, ('focus', focus), border=9, sticky='nsew')
    for name, child in [('TEntry', 'Entry'), ('TCombobox', 'Combobox')]:
        children = [(child+'.padding', {'sticky':'nswe', 'children':[(child+'.textarea', {'sticky':'nswe'})]})]
        if child == 'Combobox': children.insert(0, ('Combobox.downarrow', {'side':'right','sticky':'ns'}))
        style.layout(name, [('GE.Field', {'sticky':'nswe','children':children})])
        style.configure(name, fieldbackground='#252d38', background='#252d38', borderwidth=0)
    style.map('TCombobox', fieldbackground=[('readonly','#252d38'), ('disabled','#20252b')], selectbackground=[('readonly','#252d38')])
    thumb = rounded('thumb', '#858985', '#858985', 5)
    thumb_hover = rounded('thumb_hover', '#b5b7ac', '#b5b7ac', 5)
    style.element_create('GE.Thumb', 'image', thumb, ('active', thumb_hover), border=6, sticky='nswe')
    style.layout('Vertical.TScrollbar', [('Vertical.Scrollbar.trough', {'sticky':'ns','children':[('GE.Thumb', {'expand':'1','sticky':'nswe'})]})])
    style.configure('Vertical.TScrollbar', background='#171d25', troughcolor='#171d25', borderwidth=0, arrowsize=11, width=11)
    panel = rounded('panel', '#1a2029', '#353e49', 10)
    style.element_create('GE.Panel', 'image', panel, border=11, sticky='nswe')
    style.layout('Panel.TFrame', [('GE.Panel', {'sticky':'nswe'})])
    style.configure('Panel.TFrame', borderwidth=0)
    style.layout('FlatPanel.TFrame', [])
    style.configure('FlatPanel.TFrame', background='#1a2029')
    style.configure('Panel.TRadiobutton', background='#1a2029', foreground='#e9e3d7')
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
