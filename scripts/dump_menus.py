"""Recursively dump STRUDS menu tree to menus.txt"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import struds_ui as s
import time, pyautogui, win32gui

OUT = open(r'C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\menus.txt', 'w', encoding='utf-8')

def popup_items(h):
    return s.dump_popup(h)

def new_popups(known):
    cur = set(s._popup_windows())
    return [p for p in cur if p not in known]

def hover_item(item):
    r = item['rect']
    if not r:
        return False
    pyautogui.moveTo((r[0]+r[2])//2, (r[1]+r[3])//2)
    time.sleep(0.7)
    return True

def walk_popup(pop_hwnd, depth, prefix=''):
    items = popup_items(pop_hwnd)
    known = set(s._popup_windows())
    for idx, it in enumerate(items):
        txt = it['text'].strip() or '(sep)'
        OUT.write('  '*depth + f"{txt}   [{'SUB' if it['submenu'] else it['id']}]\n")
        OUT.flush()
        if not it['submenu'] or not it['rect']:
            continue
        before = set(s._popup_windows())
        if not hover_item(it):
            continue
        after = new_popups(before)
        if not after:
            # maybe submenu opened in same popup set delayed; retry once
            time.sleep(0.5)
            after = new_popups(before)
        if after:
            # choose the popup that is not an ancestor (deepest = last created); try each
            for sub in after:
                try:
                    walk_popup(sub, depth+1)
                except Exception as e:
                    OUT.write('  '*(depth+1)+f'<err {e}>\n')
            # after recursion, mouse is somewhere in submenu; move back to parent item to keep parent open
            hover_item(it)
            time.sleep(0.3)
        else:
            # submenu didn't open; nudge
            hover_item(it)

def main():
    s.focus()
    menus = s.top_menus()
    for name, r in menus:
        if name in ('Document Window', 'System'):
            continue
        OUT.write('='*20 + f' {name} ' + '='*20 + '\n')
        OUT.flush()
        # click top menu
        pyautogui.moveTo((r[0]+r[2])//2, (r[1]+r[3])//2)
        time.sleep(0.2)
        pyautogui.click()
        time.sleep(0.6)
        pops = s._popup_windows()
        if not pops:
            OUT.write('  <no popup>\n'); continue
        walk_popup(pops[-1], 1)
        pyautogui.press('esc')
        time.sleep(0.4)
    OUT.close()
    print('done')

if __name__ == '__main__':
    main()
