@xl_macro
@xl_menu("RC Functions", menu="Load")
def LoadRCFunc():
    try:
        imp.import_module('RC_design')
        pyxll.rebind()
        xlcAlert('RC Functions module import completed')
    except:
        xlcAlert('Module not imported')
    return
