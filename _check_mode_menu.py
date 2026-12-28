"""Check STRUDS Mode menu enabled state live."""
import sys
import win32gui
sys.path.insert(0, r'E:\Rajkumar\eccentric-footing')

main_h = None

def cb(h, _):
    global main_h
    try:
        t = win32gui.GetWindowText(h)
        if 'STRUDS 2009' in t and win32gui.IsWindowVisible(h):
            main_h = h
    except Exception:
        pass

win32gui.EnumWindows(cb, None)
print('STRUDS hwnd:', hex(main_h) if main_h else 'NOT FOUND')

if main_h:
    print('Title:', win32gui.GetWindowText(main_h))
    try:
        from pywinauto import Desktop
        app_win = Desktop(backend='win32').window(handle=main_h)
        # pywinauto 0.6.x API
        menu = app_win.menu()
        # Find the Mode top-level item index
        for i in range(menu.item_count()):
            item = menu.item(i)
            if 'Mode' in (item.text() or ''):
                sub = item.sub_menu()
                print('Mode menu items:')
                for j in range(sub.item_count()):
                    sub_item = sub.item(j)
                    state = 'EN ' if sub_item.is_enabled() else 'DIS'
                    print(f'  [{state}] {sub_item.text()}  id={sub_item.item_id()}')
                break
    except Exception as e:
        print('menu inspect error:', e)
